"""
Main pipeline: crawl → amplification → rank top N → stress → report.
Orchestrates all modules. Supports cached crawl data per domain.
"""

import asyncio
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import structlog

from zirdeli.config import AppConfig
from zirdeli.crawler import DomainCrawler
from zirdeli.crawler.models import CrawlResult
from zirdeli.amplification import AmplificationAnalyzer
from zirdeli.scoring import URLRanker
from zirdeli.scoring.models import RankedURL
from zirdeli.stress import StressEngine
from zirdeli.stress.models import StressResult
from zirdeli.reporting import ReportGenerator
from zirdeli.reporting.models import ReportContext
from zirdeli.storage import get_domain_key, get_cache_path, save_crawl_data, load_crawl_data

logger = structlog.get_logger(__name__)


def _summary(msg: str) -> None:
    """Print a single user-facing line."""
    print(f"  {msg}")


def _fmt_bytes(n: int) -> str:
    """Format bytes for console (e.g. 1234 -> 1.2 KB)."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} MB"
    if n >= 1_000:
        return f"{n / 1_000:.1f} KB"
    return f"{n} B"


def _fmt_int(n: int) -> str:
    """Format integer with thousands separator for console."""
    return f"{n:,}"


def _crawl_progress_callback(url: str, status_code: int, bytes_sent: int, bytes_received: int) -> None:
    """Print one line per crawl response: status, path, sizes."""
    status_str = str(status_code) if status_code else "ERR"
    parsed = urlparse(url)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + (parsed.query[:20] + "…" if len(parsed.query) > 20 else parsed.query)
    if len(path) > 55:
        path = path[:52] + "…"
    sent_str = _fmt_bytes(bytes_sent)
    recv_str = _fmt_bytes(bytes_received)
    print(f"  GET {status_str:>3}  {path:<55}  {sent_str:>8} sent  {recv_str:>8} recv")


def _stress_progress(elapsed_sec: float, total_sec: float, requests: int, rps: float, errors: int) -> None:
    """Single-line progress: elapsed, requests, RPS, errors."""
    remaining = max(0.0, total_sec - elapsed_sec)
    eta_str = f"ETA {remaining:.0f}s" if total_sec > 0 and remaining > 0 and total_sec < 600000 else ""
    print(
        f"\r  Elapsed {elapsed_sec:.0f}s  ·  Requests {_fmt_int(requests)}  ·  RPS {rps:,.0f}  ·  Errors {_fmt_int(errors)}  {eta_str}   ",
        end="",
        flush=True,
    )


def _prompt_use_cached_crawl(domain_key: str) -> bool:
    """Ask user whether to use existing crawl data. Default: Yes."""
    prompt = f"  Cached data for {domain_key}. Use it? [Y/n] "
    if not sys.stdin.isatty():
        return True
    try:
        answer = input(prompt).strip().lower() or "y"
        return answer != "n"
    except (EOFError, KeyboardInterrupt):
        return True


async def run_pipeline(
    start_url: str,
    config: Optional[AppConfig] = None,
    config_path: Optional[Path] = None,
    skip_stress: bool = False,
    fresh_crawl: bool = False,
    stress_all_urls: Optional[bool] = None,
) -> tuple[CrawlResult, list[RankedURL], StressResult, ReportContext]:
    """
    Run full pipeline: crawl domain → amplification → top N URLs → stress → report.
    If cached crawl data exists for the domain and fresh_crawl is False, prompts to use it (default: yes).
    Returns (crawl_result, ranked_urls, stress_result, report_context).
    """
    cfg = config or AppConfig.from_file(config_path)
    output_dir = cfg.reporting.output_dir
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(cfg.reporting.cache_dir)
    domain_key = get_domain_key(start_url)
    cache_path = get_cache_path(cache_dir, domain_key)

    test_start_utc = datetime.now(timezone.utc).isoformat()
    test_end_utc: Optional[str] = None

    print()
    print("  ZIRDELI · Resilience & L7 assessment")
    print(f"  Target: {start_url}")
    if getattr(cfg.stress, "scenario", "") == "force":
        print("  Mode: FORCE (Ctrl+C to stop)")
    print()

    crawl_result: CrawlResult
    ranked_urls: list[RankedURL]
    used_cache = False

    if not fresh_crawl and cache_path.exists():
        if _prompt_use_cached_crawl(domain_key):
            loaded = load_crawl_data(cache_path)
            if loaded:
                crawl_result, ranked_urls = loaded
                used_cache = True
                _summary("Crawl: using cached data.")
                logger.info("pipeline_using_cache", domain_key=domain_key, urls=len(crawl_result.discovered_urls))

    if not used_cache:
        _summary("Phase: Crawl")
        logger.info("pipeline_crawl_start", url=start_url)
        crawler = DomainCrawler(config=cfg)
        crawl_result = await crawler.crawl(start_url, progress_callback=_crawl_progress_callback)
        _summary(f"Crawl complete. {len(crawl_result.discovered_urls)} URLs discovered.")
        logger.info("pipeline_crawl_done", discovered=len(crawl_result.discovered_urls), errors=len(crawl_result.errors))

        amplifications = AmplificationAnalyzer.from_crawl_result(crawl_result)
        ranker = URLRanker(top_n=cfg.reporting.top_n_urls)
        ranked_urls = ranker.rank(amplifications)
        logger.info("pipeline_rank_done", top_n=len(ranked_urls))

        if save_crawl_data(cache_path, crawl_result, ranked_urls):
            logger.info("pipeline_crawl_saved", path=str(cache_path))

    stress_result: StressResult
    if not skip_stress:
        use_all = stress_all_urls if stress_all_urls is not None else cfg.reporting.stress_all_urls
        if use_all and crawl_result.discovered_urls:
            stress_urls = [
                RankedURL(url=u, rank=i + 1, score=0.0, amplification_ratio=0.0, bytes_received=0, stable_200=False)
                for i, u in enumerate(crawl_result.discovered_urls)
            ]
        elif ranked_urls:
            stress_urls = ranked_urls
        else:
            stress_urls = [
                RankedURL(url=start_url, rank=1, score=0.0, amplification_ratio=0.0, bytes_received=0, stable_200=False)
            ]
        # Never run stress with empty URL list (e.g. empty cache discovered_urls + empty ranked_urls)
        if not stress_urls:
            stress_urls = [
                RankedURL(url=start_url, rank=1, score=0.0, amplification_ratio=0.0, bytes_received=0, stable_200=False)
            ]
        _summary(f"Phase: Stress ({len(stress_urls)} URLs)")
        logger.info("pipeline_stress_start", mode=cfg.stress.mode, duration_sec=cfg.stress.duration_sec, urls=len(stress_urls))
        engine = StressEngine(config=cfg)
        is_force = getattr(cfg.stress, "scenario", "") == "force"
        if is_force:
            _summary("Ctrl+C to stop and save report.")
            def _on_sigint(sig, frame):  # noqa: B008
                engine.trigger_kill_switch()
                print("\n  Stopping… Generating report.")
            _prev_sigint = signal.signal(signal.SIGINT, _on_sigint)
        try:
            stress_result = await engine.run(stress_urls, progress_callback=_stress_progress)
        finally:
            if is_force:
                signal.signal(signal.SIGINT, signal.SIG_DFL if _prev_sigint is None else _prev_sigint)
        print()  # newline after progress line
        logger.info("pipeline_stress_done", total_requests=stress_result.total_requests, actual_rps=stress_result.actual_rps)
        test_end_utc = datetime.now(timezone.utc).isoformat()
    else:
        stress_result = StressResult()
        test_end_utc = datetime.now(timezone.utc).isoformat()

    # 5. Report context
    ctx = ReportContext(
        crawl_result=crawl_result,
        ranked_urls=ranked_urls,
        stress_result=stress_result,
        base_url=start_url,
        output_dir=output_dir,
        test_start_utc=test_start_utc,
        test_end_utc=test_end_utc,
    )

    generator = ReportGenerator(output_dir=output_dir)
    written = generator.generate_all(ctx)
    html_p = written.get("html", Path())
    json_p = written.get("json", Path())
    pdf_p = written.get("pdf", Path())
    print()
    _summary(f"Report: {html_p.name}")
    _summary(f"Report: {json_p.name}")
    _summary(f"Report: {pdf_p.name}")
    logger.info("pipeline_reports_written", paths=list(written.values()))
    print()
    _summary("Done.")
    print()

    return crawl_result, ranked_urls, stress_result, ctx


def apply_stress_flags(
    config: AppConfig,
    *,
    stress_mode: Optional[str] = None,
    aggressive: Optional[bool] = None,
    force: bool = False,
    target: str = "",
) -> None:
    """Apply --force, --aggressive, and --stress-mode. Mutates config."""
    if force:
        # Until the target stops responding. User stop (Ctrl+C or portal Stop) ends the run.
        config.stress.mode = "until_failure"  # type: ignore[assignment]
        config.stress.aggressive = True
        config.stress.scenario = "force"
        config.stress.until_failure_max_duration_sec = 604800.0  # 7 days safety cap
        config.stress.failure_threshold_ratio = 0.7  # unused in force (we never stop on error rate)
        # High threshold so brief connection blips do not end the run.
        config.stress.consecutive_failures_to_stop = 150
        config.stress.scenario_connection_hold_sec = 45.0
        config.stress.request_timeout_sec = 45.0
        logger.info("force_mode_enabled", target=target)
        return
    if stress_mode is not None:
        config.stress.mode = stress_mode  # type: ignore[assignment]
    if aggressive is not None:
        config.stress.aggressive = aggressive


def main_sync(
    start_url: str,
    config_path: Optional[Path] = None,
    skip_stress: bool = False,
    fresh_crawl: bool = False,
    stress_all_urls: Optional[bool] = None,
    stress_mode: Optional[str] = None,
    aggressive: Optional[bool] = None,
    force: bool = False,
) -> None:
    """Synchronous entry: loads config, sets up logging, runs pipeline."""
    config = AppConfig.from_file(config_path)
    if force:
        skip_stress = False
        stress_all_urls = True
    apply_stress_flags(
        config,
        stress_mode=stress_mode,
        aggressive=aggressive,
        force=force,
        target=start_url,
    )
    from zirdeli.utils.logging_config import configure_logging
    configure_logging(level=config.log_level, verbose=config.verbose)
    asyncio.run(run_pipeline(
        start_url,
        config=config,
        skip_stress=skip_stress,
        fresh_crawl=fresh_crawl,
        stress_all_urls=stress_all_urls,
    ))
