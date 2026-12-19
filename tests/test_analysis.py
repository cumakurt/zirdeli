"""Tests for reporting analysis (breaking point, defense summary, remediation)."""

from zirdeli.reporting.analysis import (
    compute_breaking_point,
    get_defense_summary,
    generate_remediation,
    OWASP_RESILIENCE_MAPPING,
)
from zirdeli.stress.models import (
    BreakingPointSummary,
    DefenseEvent,
    StressResult,
)


def test_compute_breaking_point_ramp_up() -> None:
    """Ramp-up mode with stopped_reason sets unstable_after_rps."""
    result = StressResult(
        stress_mode="ramp_up",
        ramp_up_final_rps=500.0,
        stopped_reason="ramp_up_failure",
        actual_rps=480.0,
    )
    bp = compute_breaking_point(result)
    assert bp.unstable_after_rps == 500.0
    assert "500" in bp.summary_text
    assert "unstable" in bp.summary_text.lower() or "failure" in bp.summary_text.lower()


def test_compute_breaking_point_until_failure() -> None:
    """Until-failure mode sets summary from stopped_reason."""
    result = StressResult(
        stress_mode="until_failure",
        stopped_reason="failure_threshold",
        actual_rps=1200.0,
    )
    bp = compute_breaking_point(result)
    assert bp.unstable_after_rps == 1200.0
    assert "failure" in bp.summary_text.lower() or "1200" in bp.summary_text


def test_compute_breaking_point_user_stop_is_not_a_failure() -> None:
    """Operator stop and the time limit are not target-failure conditions."""
    user = compute_breaking_point(
        StressResult(stress_mode="until_failure", stopped_reason="user", actual_rps=300.0)
    )
    timed = compute_breaking_point(
        StressResult(stress_mode="until_failure", stopped_reason="duration", actual_rps=300.0)
    )
    assert user.unstable_after_rps is None or user.unstable_after_rps == 0
    assert "operator" in user.summary_text.lower()
    assert "failure condition" not in user.summary_text.lower()
    assert "time limit" in timed.summary_text.lower()
    assert "failure condition" not in timed.summary_text.lower()


def test_compute_breaking_point_fixed_duration_empty_timeline() -> None:
    """Fixed duration with no timeline still produces summary text."""
    result = StressResult(
        duration_sec=60.0,
        total_requests=1000,
        actual_rps=100.0,
        error_count=0,
        request_timeline=[],
    )
    bp = compute_breaking_point(result)
    assert bp.summary_text
    assert "100" in bp.summary_text or "RPS" in bp.summary_text


def test_get_defense_summary() -> None:
    """Defense summary aggregates 429/503/403 and Retry-After."""
    events = [
        DefenseEvent(timestamp_sec=1.0, status_code=429, retry_after="60", url="https://example.com/a"),
        DefenseEvent(timestamp_sec=2.0, status_code=503, retry_after=None, url="https://example.com/b"),
        DefenseEvent(timestamp_sec=3.0, status_code=429, retry_after="30", url="https://example.com/c"),
    ]
    summary = get_defense_summary(events)
    assert summary["total_defense_events"] == 3
    assert summary["by_status"]["429"] == 2
    assert summary["by_status"]["503"] == 1
    assert summary["first_429_at_sec"] == 1.0
    assert summary["first_503_at_sec"] == 2.0
    assert summary["retry_after_used_count"] == 2


def test_get_defense_summary_empty() -> None:
    """Empty events returns zeros."""
    summary = get_defense_summary([])
    assert summary["total_defense_events"] == 0
    assert summary["retry_after_used_count"] == 0


def test_generate_remediation_high_error_rate() -> None:
    """High error rate can suggest rate limiting."""
    result = StressResult(total_requests=500, error_count=300, actual_rps=200.0)
    bp = BreakingPointSummary()
    rem = generate_remediation(result, bp, [])
    titles = [r["title"] for r in rem]
    assert any("rate" in t.lower() for t in titles)


def test_generate_remediation_503_suggests_overload() -> None:
    """503 events suggest overload handling."""
    result = StressResult(total_requests=100, error_count=0)
    events = [DefenseEvent(timestamp_sec=0, status_code=503, retry_after=None, url="")]
    rem = generate_remediation(result, BreakingPointSummary(), events)
    assert any(r.get("category") == "architecture" for r in rem)


def test_owasp_mapping_non_empty() -> None:
    """OWASP resilience mapping is defined."""
    assert len(OWASP_RESILIENCE_MAPPING) >= 1
    for item in OWASP_RESILIENCE_MAPPING:
        assert "id" in item
        assert "name" in item
        assert "description" in item
