"""Report data context."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from zirdeli.crawler.models import CrawlResult
from zirdeli.scoring.models import RankedURL
from zirdeli.stress.models import StressResult


@dataclass
class ReportContext:
    """All data needed to generate reports."""

    crawl_result: CrawlResult
    ranked_urls: List[RankedURL]
    stress_result: StressResult
    base_url: str
    output_dir: Path
    test_start_utc: Optional[str] = None  # ISO datetime when test run started
    test_end_utc: Optional[str] = None    # ISO datetime when test run ended

    client_metrics: dict | None = None

    def to_dict(self) -> Dict[str, Any]:
        """For JSON export and template context."""
        crawl_bytes_sent = sum(m.bytes_sent for m in self.crawl_result.metrics.values())
        crawl_bytes_received = sum(m.bytes_received for m in self.crawl_result.metrics.values())
        stress_bytes_sent = self.stress_result.total_bytes_sent
        stress_bytes_received = self.stress_result.total_bytes_received
        if stress_bytes_sent == 0 and self.stress_result.total_requests > 0:
            dispatches = (self.client_metrics or {}).get("sent_headers", self.stress_result.total_requests)
            stress_bytes_sent = dispatches * 450
        total_bytes_sent = crawl_bytes_sent + stress_bytes_sent
        total_bytes_received = crawl_bytes_received + stress_bytes_received

        # Crawl stats
        crawl_errors_count = len(self.crawl_result.errors)
        crawl_response_times: List[float] = []
        for m in self.crawl_result.metrics.values():
            crawl_response_times.extend(m.response_times_ms)
        crawl_avg_response_ms = sum(crawl_response_times) / len(crawl_response_times) if crawl_response_times else 0.0
        crawl_min_response_ms = min(crawl_response_times) if crawl_response_times else 0.0
        crawl_max_response_ms = max(crawl_response_times) if crawl_response_times else 0.0

        # Stress stats
        total_req = self.stress_result.total_requests
        stress_success_rate_pct = (
            (self.stress_result.total_responses / total_req * 100.0) if total_req > 0 else 0.0
        )
        stress_error_rate_pct = (
            (self.stress_result.error_count / total_req * 100.0) if total_req > 0 else 0.0
        )
        stress_avg_bytes_per_response = (
            self.stress_result.total_bytes_received / self.stress_result.total_responses
            if self.stress_result.total_responses > 0 else 0
        )

        return {
            "base_url": self.base_url,
            "client_metrics": self.client_metrics,
            "test_start_utc": self.test_start_utc,
            "test_end_utc": self.test_end_utc,
            "discovered_urls_count": len(self.crawl_result.discovered_urls),
            "top_risky_urls": [u.model_dump() for u in self.ranked_urls],
            "link_map_size": len(self.crawl_result.link_map),
            "crawl_stats": {
                "errors_count": crawl_errors_count,
                "avg_response_time_ms": round(crawl_avg_response_ms, 2),
                "min_response_time_ms": round(crawl_min_response_ms, 2),
                "max_response_time_ms": round(crawl_max_response_ms, 2),
                "pages_with_metrics": len(self.crawl_result.metrics),
            },
            "traffic": {
                "crawl_bytes_sent": crawl_bytes_sent,
                "crawl_bytes_received": crawl_bytes_received,
                "stress_bytes_sent": stress_bytes_sent,
                "stress_bytes_received": stress_bytes_received,
                "total_bytes_sent": total_bytes_sent,
                "total_bytes_received": total_bytes_received,
            },
            "stress": {
                "total_requests": self.stress_result.total_requests,
                "total_responses": self.stress_result.total_responses,
                "total_bytes_sent": self.stress_result.total_bytes_sent,
                "duration_sec": self.stress_result.duration_sec,
                "actual_rps": self.stress_result.actual_rps,
                "error_count": self.stress_result.error_count,
                "kill_switch_triggered": self.stress_result.kill_switch_triggered,
                "status_code_distribution": self.stress_result.status_code_distribution,
                "stress_mode": self.stress_result.stress_mode,
                "stopped_reason": self.stress_result.stopped_reason,
                "ramp_up_final_rps": self.stress_result.ramp_up_final_rps,
                "success_rate_pct": round(stress_success_rate_pct, 2),
                "error_rate_pct": round(stress_error_rate_pct, 2),
                "avg_bytes_per_response": int(stress_avg_bytes_per_response),
                "scenario_type": getattr(self.stress_result, "scenario_type", "uniform"),
                "request_timeline": [b.model_dump() for b in getattr(self.stress_result, "request_timeline", [])],
                "defense_events": [e.model_dump() for e in getattr(self.stress_result, "defense_events", [])],
                "error_type_distribution": getattr(self.stress_result, "error_type_distribution", {}),
                "breaking_point": self.stress_result.breaking_point.model_dump() if self.stress_result.breaking_point else None,
                # Professional performance metrics
                "percentile_p50_ms": getattr(self.stress_result, "percentile_p50_ms", 0.0),
                "percentile_p95_ms": getattr(self.stress_result, "percentile_p95_ms", 0.0),
                "percentile_p99_ms": getattr(self.stress_result, "percentile_p99_ms", 0.0),
                "min_response_time_ms": getattr(self.stress_result, "min_response_time_ms", 0.0),
                "max_response_time_ms": getattr(self.stress_result, "max_response_time_ms", 0.0),
                "avg_response_time_ms": getattr(self.stress_result, "avg_response_time_ms", 0.0),
                "apdex_score": getattr(self.stress_result, "apdex_score", 0.0),
                "apdex_threshold_ms": getattr(self.stress_result, "apdex_threshold_ms", 500.0),
                "failed_urls": getattr(self.stress_result, "failed_urls", []),
                "slowest_urls": getattr(self.stress_result, "slowest_urls", []),
            },
            "resource_snapshots": [s.model_dump() for s in self.stress_result.resource_snapshots],
        }
