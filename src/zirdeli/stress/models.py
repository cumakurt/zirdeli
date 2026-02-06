"""Stress engine data models: metrics, defense events, breaking point, timeline."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field as PydanticField


class ResourceSnapshot(BaseModel):
    """Point-in-time CPU, RAM, network usage."""

    timestamp_sec: float = 0.0
    cpu_percent: float = 0.0
    ram_percent: float = 0.0
    network_bytes_sent: float = 0.0
    network_bytes_recv: float = 0.0


class DefenseEvent(BaseModel):
    """Server defense response: rate limit, overload, forbidden."""

    timestamp_sec: float = 0.0
    status_code: int = 0  # 429, 503, 403
    retry_after: Optional[str] = None  # raw header value
    url: str = ""  # endpoint that returned this


class TimeBucket(BaseModel):
    """Aggregated request metrics per time window (e.g. 1s) for timeline charts."""

    timestamp_sec: float = 0.0
    request_count: int = 0
    error_count: int = 0
    total_response_time_ms: float = 0.0
    status_2xx: int = 0
    status_4xx: int = 0
    status_5xx: int = 0
    status_429: int = 0
    status_503: int = 0
    status_403: int = 0
    timeouts: int = 0
    connection_resets: int = 0


class BreakingPointSummary(BaseModel):
    """Breaking point analysis: when the application became unstable."""

    unstable_after_rps: Optional[float] = None  # approximate RPS at which instability began
    first_latency_spike_rps: Optional[float] = None
    first_error_burst_rps: Optional[float] = None
    sustained_timeout_rps: Optional[float] = None
    summary_text: str = ""  # human-readable: "Application becomes unstable after ~X RPS"


class StressResult(BaseModel):
    """Result of stress run: requests, errors, resource history, defense events, breaking point."""

    total_requests: int = 0
    total_responses: int = 0
    total_bytes_sent: int = 0
    total_bytes_received: int = 0
    duration_sec: float = 0.0
    actual_rps: float = 0.0
    error_count: int = 0
    resource_snapshots: List[ResourceSnapshot] = PydanticField(default_factory=list)
    status_code_distribution: Dict[int, int] = PydanticField(default_factory=dict)
    kill_switch_triggered: bool = False
    stress_mode: str = ""
    stopped_reason: str = ""
    ramp_up_final_rps: float = 0.0

    # Impact-focused metrics and resilience analysis
    scenario_type: str = "uniform"  # uniform | burst_idle | api_abuse | cache_bypass | slow_request
    request_timeline: List[TimeBucket] = PydanticField(default_factory=list)  # time-bucketed metrics
    defense_events: List[DefenseEvent] = PydanticField(default_factory=list)
    breaking_point: Optional[BreakingPointSummary] = None
    error_type_distribution: Dict[str, int] = PydanticField(
        default_factory=dict,
        description="timeout | connection_reset | 4xx | 5xx counts",
    )

    # Professional performance metrics (percentiles, Apdex)
    response_times_ms: List[float] = PydanticField(
        default_factory=list,
        description="All individual response times in ms for percentile calculation (sampled if too many)",
    )
    percentile_p50_ms: float = 0.0
    percentile_p95_ms: float = 0.0
    percentile_p99_ms: float = 0.0
    min_response_time_ms: float = 0.0
    max_response_time_ms: float = 0.0
    avg_response_time_ms: float = 0.0
    apdex_score: float = 0.0  # Application Performance Index (0-1)
    apdex_threshold_ms: float = 500.0  # T value for Apdex calculation

    # Detailed error tracking
    failed_urls: List[str] = PydanticField(
        default_factory=list,
        description="Sample of URLs that failed (capped at 100)",
    )
    slowest_urls: List[Dict[str, float]] = PydanticField(
        default_factory=list,
        description="Top 10 slowest URLs with their response times",
    )
