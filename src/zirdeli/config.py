"""
Configuration management via file and environment.
All limits and behavior are configurable.
"""

from pathlib import Path
from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

StressMode = Literal["resource_aware", "max_traffic", "until_failure", "ramp_up"]


class CrawlerConfig(BaseSettings):
    """Crawler behavior and limits."""

    model_config = SettingsConfigDict(env_prefix="ZIRDELI_CRAWLER_")

    respect_robots_txt: bool = Field(default=False, description="Optional robots.txt support")
    max_depth: int = Field(default=5, ge=1, le=20, description="Max crawl depth")
    max_urls_per_domain: int = Field(default=5000, ge=100, le=50000, description="Max URLs to discover per domain")
    request_timeout_sec: float = Field(default=15.0, ge=1.0, le=120.0)
    follow_http_to_https_redirect: bool = Field(default=True)
    max_redirects: int = Field(default=5, ge=0, le=20)
    param_flood_protection: bool = Field(default=True, description="Limit same path with many query params")
    max_query_params_per_path: int = Field(default=20, ge=5, le=200)
    max_concurrent: int = Field(default=50, ge=5, le=200, description="Max concurrent HTTP requests during crawl")

    # Professional discovery (sitemaps, common paths)
    use_sitemap: bool = Field(default=True, description="Discover URLs via sitemap.xml and robots.txt Sitemap directives")
    use_common_paths: bool = Field(default=True, description="Probe well-known paths (admin, api, login, etc.) for discovery")
    max_sitemaps: int = Field(default=50, ge=1, le=200, description="Max sitemap files to follow (sitemap index recursion)")
    common_paths_concurrent: int = Field(default=30, ge=5, le=100, description="Concurrency when probing common paths")

    # Enhanced link extraction (beyond <a href>)
    extract_forms: bool = Field(default=True, description="Extract form action URLs for discovery")
    extract_script_iframe: bool = Field(default=True, description="Extract script src and iframe src (same-domain) for discovery")
    extract_link_meta: bool = Field(default=True, description="Extract link rel=canonical/alternate and meta refresh URLs")


class MetricsConfig(BaseSettings):
    """Metrics collection settings."""

    model_config = SettingsConfigDict(env_prefix="ZIRDELI_METRICS_")

    track_response_times: bool = Field(default=True)
    track_bytes_sent_received: bool = Field(default=True)
    track_status_codes: bool = Field(default=True)


class StressConfig(BaseSettings):
    """Stress engine and resource-aware limits."""

    model_config = SettingsConfigDict(env_prefix="ZIRDELI_STRESS_")

    mode: StressMode = Field(
        default="resource_aware",
        description="resource_aware=adjust concurrency by CPU/RAM; max_traffic=full concurrency; until_failure=run until error threshold; ramp_up=increase RPS until failure",
    )
    aggressive: bool = Field(
        default=False,
        description="When True, disables kill_switch and allows unlimited/high RPS for max load (authorized use only).",
    )
    max_rps: int = Field(default=5000, ge=1, le=1_000_000, description="Maximum requests per second (ignored when aggressive)")
    max_concurrent: int = Field(default=500, ge=1, le=20_000)
    duration_sec: float = Field(default=60.0, ge=5.0, le=86400.0, description="Test duration limit (safety cap in until_failure/ramp_up)")
    request_timeout_sec: float = Field(default=30.0, ge=5.0, le=120.0, description="Per-request timeout; lower = fail fast, more RPS")
    cpu_threshold_increase: float = Field(default=60.0, ge=10.0, le=95.0, description="CPU %% below which to increase concurrency")
    ram_threshold_decrease: float = Field(default=75.0, ge=50.0, le=98.0, description="RAM %% above which to decrease concurrency")
    resource_check_interval_sec: float = Field(default=2.0, ge=0.5, le=10.0)
    min_concurrent: int = Field(default=10, ge=1, le=500)
    max_concurrent_cap: int = Field(default=2000, ge=10, le=20_000)
    kill_switch_enabled: bool = Field(default=True)

    # Until-failure mode: stop when error rate or consecutive failures hit threshold
    failure_threshold_ratio: float = Field(default=0.5, ge=0.1, le=1.0, description="Stop when error_rate >= this (until_failure)")
    consecutive_failures_to_stop: int = Field(default=10, ge=1, le=1000)
    until_failure_max_duration_sec: float = Field(default=3600.0, ge=60.0, le=86400.0)

    # Ramp-up mode: increase RPS until target starts failing
    ramp_up_initial_rps: int = Field(default=100, ge=1, le=10000)
    ramp_up_step_rps: int = Field(default=100, ge=1, le=5000)
    ramp_up_interval_sec: float = Field(default=30.0, ge=5.0, le=300.0)

    # POST requests (optional)
    allow_post: bool = Field(default=False, description="Allow POST requests in stress (same URL as GET)")
    post_ratio: float = Field(default=0.0, ge=0.0, le=1.0, description="Fraction of requests that are POST (0=GET only, 1=POST only)")

    # Warm-up phase before main stress (stabilize target, fill caches)
    warm_up_duration_sec: float = Field(default=0.0, ge=0.0, le=300.0, description="Warm-up duration (0=disabled)")
    warm_up_rps: int = Field(default=50, ge=1, le=5000, description="RPS during warm-up phase")

    # Custom request payload (authorized testing only)
    custom_headers: Optional[str] = Field(default=None, description="JSON array of {name, value} for extra headers per request")
    custom_post_body: Optional[str] = Field(default=None, description="Raw body for POST requests (overridden by GraphQL when graphql_stress_enabled)")
    custom_post_body_content_type: Optional[str] = Field(default="application/json", description="Content-Type when custom_post_body is set")
    graphql_stress_enabled: bool = Field(default=False, description="Use GraphQL POST bodies; requires graphql_queries")
    graphql_queries: Optional[str] = Field(default=None, description="JSON array of query strings, e.g. [\"query { __typename }\"]")

    # L7 resilience scenarios (authorized testing only)
    scenario: str = Field(
        default="uniform",
        description="uniform | burst_idle | api_abuse | cache_bypass | spike | gradual_ramp | connection_saturation | heavy_post",
    )
    use_session: bool = Field(default=False, description="Reuse cookies/session (session exhaustion testing)")
    auth_header_value: Optional[str] = Field(default=None, description="Optional Authorization header value for protected endpoints")
    # burst_idle: alternate burst then idle (seconds per phase)
    scenario_burst_idle_burst_sec: float = Field(default=10.0, ge=1.0, le=300.0, description="Burst phase duration (s)")
    scenario_burst_idle_idle_sec: float = Field(default=5.0, ge=0.5, le=120.0, description="Idle phase duration (s)")
    # spike: short period at higher RPS then normal
    scenario_spike_multiplier: float = Field(default=3.0, ge=1.5, le=20.0, description="RPS multiplier during spike phase")
    scenario_spike_duration_sec: float = Field(default=10.0, ge=1.0, le=120.0, description="Spike phase duration (s)")
    # connection_saturation: hold connections longer to stress connection limits
    scenario_connection_hold_sec: float = Field(default=30.0, ge=5.0, le=120.0, description="Per-request timeout when scenario=connection_saturation")
    # Progress reporting (console)
    progress_interval_sec: float = Field(default=3.0, ge=1.0, le=30.0, description="Interval for progress/ETA updates (s)")

    # Professional metrics
    apdex_threshold_ms: float = Field(default=500.0, ge=50.0, le=10000.0, description="Apdex T value in ms. Satisfied <= T, Tolerating <= 4T, Frustrated > 4T")


class ReportingConfig(BaseSettings):
    """Report output settings."""

    model_config = SettingsConfigDict(env_prefix="ZIRDELI_REPORT_")

    output_dir: Path = Field(default=Path("reports"), description="Report output directory")
    cache_dir: Path = Field(default=Path(".zirdeli_data"), description="Directory for cached crawl data per domain")
    html_enabled: bool = Field(default=True)
    json_enabled: bool = Field(default=True)
    top_n_urls: int = Field(default=100, ge=10, le=500)
    stress_all_urls: bool = Field(
        default=False,
        description="When True, stress all discovered URLs instead of only top N (more traffic, more endpoints).",
    )


class AppConfig(BaseSettings):
    """Aggregate application configuration."""

    model_config = SettingsConfigDict(
        env_prefix="ZIRDELI_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    verbose: bool = Field(default=True, description="Verbose logging during development")
    log_level: str = Field(default="WARNING", description="Log level: DEBUG, INFO, WARNING, ERROR")

    crawler: CrawlerConfig = Field(default_factory=CrawlerConfig)
    metrics: MetricsConfig = Field(default_factory=MetricsConfig)
    stress: StressConfig = Field(default_factory=StressConfig)
    reporting: ReportingConfig = Field(default_factory=ReportingConfig)

    @classmethod
    def from_yaml(cls, path: Path) -> "AppConfig":
        """Load config from a YAML file (optional dependency)."""
        try:
            import yaml
            data = yaml.safe_load(path.read_text()) or {}
            return cls(**data)
        except ImportError:
            raise ImportError("PyYAML required for YAML config: pip install pyyaml")
        except Exception as e:
            raise ValueError(f"Invalid config file: {e}") from e

    @classmethod
    def from_file(cls, path: Optional[Path] = None) -> "AppConfig":
        """Load config from default path or given path."""
        path = path or Path("config.yaml")
        if path.exists():
            return cls.from_yaml(path)
        path = Path("config.yml")
        if path.exists():
            return cls.from_yaml(path)
        return cls()
