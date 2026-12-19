"""
Resilience analysis: breaking point, defense response, remediation, OWASP mapping.
Produces actionable findings for enterprise reports.
"""

from typing import List

from zirdeli.stress.models import (
    BreakingPointSummary,
    DefenseEvent,
    StressResult,
    TimeBucket,
)


# OWASP API Security / ASVS mapping for L7 DoS and resilience
OWASP_RESILIENCE_MAPPING = [
    {
        "id": "API4:2023",
        "name": "Unrestricted Resource Consumption",
        "description": "APIs do not restrict message sizes or rates; can lead to DoS.",
        "relevance": "L7 DoS, rate limiting, request size limits.",
    },
    {
        "id": "ASVS 5.1",
        "name": "Availability",
        "description": "Verify that the application can be shut down gracefully.",
        "relevance": "Service continuity, graceful degradation.",
    },
    {
        "id": "Resilience",
        "name": "Service Continuity",
        "description": "Application-layer stress tests measure how the service degrades under load.",
        "relevance": "Breaking point, latency spike, error rate.",
    },
]


def compute_breaking_point(result: StressResult) -> BreakingPointSummary:
    """
    Derive breaking point from stress result.
    Uses ramp_up_final_rps and stopped_reason when available; else infers from timeline.
    """
    summary = BreakingPointSummary()
    if result.stress_mode == "ramp_up" and result.ramp_up_final_rps > 0:
        rps = result.ramp_up_final_rps
        summary.unstable_after_rps = rps
        summary.first_error_burst_rps = rps
        if result.stopped_reason == "ramp_up_failure":
            summary.summary_text = (
                f"Application becomes unstable after approximately {rps:.0f} RPS. "
                "Error rate exceeded threshold during ramp-up; service degradation detected."
            )
        else:
            summary.summary_text = (
                f"Ramp-up reached {rps:.0f} RPS before stopping ({result.stopped_reason})."
            )
        return summary
    if result.stress_mode == "until_failure" and result.stopped_reason:
        rps = result.actual_rps
        if result.stopped_reason == "user":
            summary.summary_text = f"Run stopped by the operator at approximately {rps:.0f} RPS."
            return summary
        if result.stopped_reason in ("duration", "max_duration"):
            summary.summary_text = f"Run reached its time limit at approximately {rps:.0f} RPS."
            return summary
        summary.unstable_after_rps = rps
        summary.summary_text = (
            f"Test stopped after failure condition: {result.stopped_reason}. "
            f"Approximate load at failure: {rps:.0f} RPS."
        )
        return summary
    # Fixed duration: infer from request_timeline if we have latency/error spikes
    if result.request_timeline:
        first_spike_rps = None
        first_error_rps = None
        base_latency = None
        for b in result.request_timeline:
            if b.request_count == 0:
                continue
            avg_ms = b.total_response_time_ms / b.request_count if b.request_count else 0
            if base_latency is None:
                base_latency = avg_ms
            if base_latency and avg_ms > base_latency * 2 and first_spike_rps is None:
                first_spike_rps = b.request_count  # approximate RPS for that bucket
            if b.error_count > 0 and first_error_rps is None:
                first_error_rps = b.request_count
        if first_spike_rps is not None:
            summary.first_latency_spike_rps = float(first_spike_rps)
        if first_error_rps is not None:
            summary.first_error_burst_rps = float(first_error_rps)
        if result.actual_rps > 0 and result.error_count > 0:
            summary.summary_text = (
                f"During fixed-duration test: {result.actual_rps:.0f} RPS achieved, "
                f"{result.error_count} errors. Review timeline for latency and error spikes."
            )
        else:
            summary.summary_text = (
                f"Fixed-duration test: {result.actual_rps:.0f} RPS, "
                f"success rate {100 - (result.error_count / max(1, result.total_requests) * 100):.1f}%."
            )
    else:
        summary.summary_text = (
            f"Stress completed: {result.actual_rps:.0f} RPS over {result.duration_sec:.0f}s. "
            f"Errors: {result.error_count}. Run ramp_up or until_failure mode for breaking point."
        )
    return summary


def generate_remediation(
    result: StressResult,
    breaking_point: BreakingPointSummary,
    defense_events: List[DefenseEvent],
) -> List[dict]:
    """
    Generate prioritized remediation recommendations from findings.
    Returns list of { priority, title, description, category }.
    """
    recommendations: List[dict] = []
    has_rate_limit = any(e.status_code == 429 for e in defense_events)
    has_overload = any(e.status_code == 503 for e in defense_events)
    has_forbidden = any(e.status_code == 403 for e in defense_events)
    retry_after_used = any(e.retry_after for e in defense_events)
    high_error_rate = (
        result.total_requests > 0
        and (result.error_count / result.total_requests) >= 0.1
    )

    if not has_rate_limit and (result.actual_rps > 100 or high_error_rate):
        recommendations.append({
            "priority": "high",
            "title": "Implement rate limiting",
            "description": "No 429 (Too Many Requests) observed. Add application or gateway rate limiting to cap request rate per client and prevent resource exhaustion.",
            "category": "rate_limit",
        })
    if has_rate_limit and not retry_after_used:
        recommendations.append({
            "priority": "medium",
            "title": "Use Retry-After header",
            "description": "Rate limiting (429) was observed. Consider adding Retry-After so clients can back off correctly.",
            "category": "rate_limit",
        })
    if has_overload:
        recommendations.append({
            "priority": "high",
            "title": "Improve overload handling",
            "description": "503 (Service Unavailable) indicates the service was overloaded. Add capacity, caching, or queueing to handle load spikes.",
            "category": "architecture",
        })
    if breaking_point.unstable_after_rps and breaking_point.unstable_after_rps < 500:
        recommendations.append({
            "priority": "high",
            "title": "Increase capacity or add caching",
            "description": f"Breaking point at ~{breaking_point.unstable_after_rps:.0f} RPS is low. Consider horizontal scaling, caching (e.g. response cache), or optimizing heavy endpoints.",
            "category": "architecture",
        })
    count_5xx = sum(
        v for k, v in result.status_code_distribution.items() if 500 <= k < 600
    )
    if count_5xx > 0 or "5xx" in (result.error_type_distribution or {}):
        recommendations.append({
            "priority": "high",
            "title": "Reduce server errors under load",
            "description": "5xx responses indicate backend failure under load. Harden application and dependencies; add circuit breakers and timeouts.",
            "category": "architecture",
        })
    if not has_forbidden and result.actual_rps > 200:
        recommendations.append({
            "priority": "low",
            "title": "Consider WAF / abuse detection",
            "description": "At high request rates, consider WAF or abuse detection to distinguish legitimate load from attack patterns.",
            "category": "waf",
        })
    if high_error_rate and result.request_timeline:
        recommendations.append({
            "priority": "medium",
            "title": "Add timeouts and connection limits",
            "description": "High error rate may include timeouts. Set appropriate client and server timeouts; limit concurrent connections per client.",
            "category": "architecture",
        })
    if result.kill_switch_triggered:
        recommendations.append({
            "priority": "medium",
            "title": "Client-side resource cap",
            "description": "Test was stopped by local kill-switch (high RAM). For production, ensure targets have sufficient capacity or run tests from dedicated load generators.",
            "category": "operational",
        })
    return recommendations


def get_defense_summary(defense_events: List[DefenseEvent]) -> dict:
    """Summarize when and how defense (429/503/403) responded."""
    by_status: dict = {}
    for e in defense_events:
        by_status[str(e.status_code)] = by_status.get(str(e.status_code), 0) + 1
    first_429_sec = next((e.timestamp_sec for e in defense_events if e.status_code == 429), None)
    first_503_sec = next((e.timestamp_sec for e in defense_events if e.status_code == 503), None)
    first_403_sec = next((e.timestamp_sec for e in defense_events if e.status_code == 403), None)
    retry_after_count = sum(1 for e in defense_events if e.retry_after)
    return {
        "total_defense_events": len(defense_events),
        "by_status": by_status,
        "first_429_at_sec": first_429_sec,
        "first_503_at_sec": first_503_sec,
        "first_403_at_sec": first_403_sec,
        "retry_after_used_count": retry_after_count,
    }
