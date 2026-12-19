"""
Resource-aware stress engine with multiple modes.
- resource_aware: adjust concurrency by CPU/RAM; kill_switch; RPS cap.
- max_traffic: full concurrency; optional aggressive (no kill_switch, high RPS).
- until_failure: run until error rate or consecutive failures hit threshold.
- ramp_up: increase RPS step by step until target starts failing.
Supports: session (cookie_jar), Authorization header, scenarios (api_abuse, cache_bypass, burst_idle).
Records: request timeline, defense events, error types. Optional progress_callback for ETA/request count.
"""

import asyncio
import random
import time
from collections import defaultdict
from typing import Callable, Dict, List, Optional

import aiohttp
import structlog

from zirdeli.config import AppConfig, StressConfig
from zirdeli.scoring.models import RankedURL
from zirdeli.stress.models import (
    DefenseEvent,
    ResourceSnapshot,
    StressResult,
    TimeBucket,
)
from zirdeli.stress.resource_monitor import (
    take_snapshot,
    should_increase_concurrency,
    should_decrease_concurrency,
)
from zirdeli.stress.scenarios import (
    build_request_body,
    effective_rps_gradual_ramp,
    effective_rps_spike,
    get_custom_headers,
    headers_for_scenario,
    request_timeout_for_scenario,
    url_with_scenario,
)
from zirdeli.utils.headers import random_headers
from zirdeli.utils.transport import failure_kind

logger = structlog.get_logger(__name__)

# Type for progress callback: (elapsed_sec, total_duration_sec, requests_sent, rps, errors) -> None
ProgressCallback = Callable[[float, float, int, float, int], None]

MAX_TIMELINE_BUCKETS = 300  # cap timeline to last 300 seconds (or 300 buckets)
DEFENSE_STATUS_CODES = (429, 503, 403)

# Minimum concurrent connections when aggressive + max_traffic/until_failure (turbo)
TURBO_MIN_CONCURRENT = 5000


class StressEngine:
    """
    Runs stress on a list of URLs with configurable mode.
    Worker count = max_concurrent (independent of URL count) for maximum traffic.
    """

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()
        self.cfg: StressConfig = self.config.stress
        self.portal_monitor = None
        self._kill_switch = False

    def trigger_kill_switch(self) -> None:
        """Stop the stress run as soon as possible."""
        self._kill_switch = True
        logger.warning("kill_switch_triggered")

    async def _await_workers(self, workers: List[asyncio.Task], end_time: float, stop_reason: Optional[List[str]] = None) -> None:
        """Wait for workers, and cancel any still running when the deadline or stop hits.

        In-flight requests otherwise keep the run alive until their own timeout.
        """
        reason = stop_reason if stop_reason is not None else []

        async def watch() -> None:
            while not self._kill_switch and time.perf_counter() < end_time and not reason:
                await asyncio.sleep(0.05)
            for task in workers:
                if not task.done():
                    task.cancel()

        watcher = asyncio.create_task(watch())
        try:
            await asyncio.gather(*workers, return_exceptions=True)
        finally:
            watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass

    def _assign_stop_reason(self, result: StressResult, end_time: float, stop_reason: Optional[List[str]] = None) -> None:
        """Record why the run ended. A user stop wins over the clock passing while requests drain."""
        if result.stopped_reason:
            return
        if self._kill_switch and not result.kill_switch_triggered:
            result.stopped_reason = "user"
        elif stop_reason:
            result.stopped_reason = stop_reason[0]
        elif time.perf_counter() >= end_time:
            result.stopped_reason = "duration"

    def _effective_kill_switch(self) -> bool:
        """Kill switch disabled in aggressive or max_traffic/until_failure/ramp_up when aggressive."""
        if self.cfg.aggressive:
            return False
        return self.cfg.kill_switch_enabled

    def _effective_max_rps(self) -> Optional[int]:
        """Unlimited RPS when aggressive or in until_failure/ramp_up (cap applied separately)."""
        if self.cfg.aggressive and self.cfg.mode in ("max_traffic", "until_failure", "ramp_up"):
            return None  # no cap
        return self.cfg.max_rps

    async def run(
        self,
        urls: List[RankedURL],
        duration_sec: Optional[float] = None,
        max_rps: Optional[int] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> StressResult:
        """
        Run stress on given URLs. Optional progress_callback(elapsed_sec, total_sec, requests, rps, errors).
        """
        if self.portal_monitor and self.portal_monitor.reason:
            return StressResult(stopped_reason=self.portal_monitor.reason)
        self._kill_switch = False
        url_list = [u.url for u in urls]
        if not url_list:
            return StressResult(duration_sec=0)

        # Warm-up phase: low RPS for a short duration to stabilize target and caches
        warm_up_sec = getattr(self.cfg, "warm_up_duration_sec", 0.0) or 0.0
        warm_up_rps_val = getattr(self.cfg, "warm_up_rps", 50) or 50
        if warm_up_sec > 0 and warm_up_rps_val > 0:
            logger.info("warm_up_start", duration_sec=warm_up_sec, rps=warm_up_rps_val)
            await self._run_fixed_duration(
                url_list, warm_up_sec, warm_up_rps_val,
                collect_into=None, inner_mode="max_traffic", progress_callback=None,
            )
            logger.info("warm_up_done")

        mode = self.cfg.mode
        if mode == "ramp_up":
            return await self._run_ramp_up(url_list, max_rps, progress_callback)
        if mode == "until_failure":
            return await self._run_until_failure(url_list, duration_sec, max_rps, progress_callback)
        duration_sec = duration_sec or self.cfg.duration_sec
        effective_rps = max_rps if max_rps is not None else self._effective_max_rps()
        return await self._run_fixed_duration(url_list, duration_sec, effective_rps, progress_callback=progress_callback)

    async def _run_ramp_up(
        self,
        url_list: List[str],
        max_rps_override: Optional[int],
        progress_callback: Optional[ProgressCallback] = None,
    ) -> StressResult:
        """Ramp up RPS until target starts failing (error rate exceeds threshold)."""
        current_rps = max_rps_override or self.cfg.ramp_up_initial_rps
        step = self.cfg.ramp_up_step_rps
        interval = self.cfg.ramp_up_interval_sec
        max_duration = self.cfg.until_failure_max_duration_sec
        failure_ratio = self.cfg.failure_threshold_ratio
        result = StressResult(duration_sec=0, stress_mode="ramp_up")
        start_time = time.perf_counter()

        while time.perf_counter() - start_time < max_duration and not self._kill_switch:
            result_window = await self._run_fixed_duration(
                url_list, interval, current_rps, collect_into=None, inner_mode="max_traffic", progress_callback=progress_callback
            )
            # Merge window stats into result
            result.total_requests += result_window.total_requests
            result.total_responses += result_window.total_responses
            result.total_bytes_received += result_window.total_bytes_received
            result.error_count += result_window.error_count
            for k, v in result_window.status_code_distribution.items():
                result.status_code_distribution[k] = result.status_code_distribution.get(k, 0) + v
            result.resource_snapshots.extend(result_window.resource_snapshots)
            result.kill_switch_triggered = result_window.kill_switch_triggered
            # Keep last window's request_timeline and defense/error_type for report charts
            result.request_timeline = getattr(result_window, "request_timeline", []) or []
            result.defense_events = getattr(result_window, "defense_events", []) or []
            result.error_type_distribution = dict(getattr(result_window, "error_type_distribution", {}) or {})

            elapsed = time.perf_counter() - start_time
            result.duration_sec = elapsed
            total = result.total_requests
            if total > 0:
                error_rate = result.error_count / total
                if error_rate >= failure_ratio:
                    result.stopped_reason = "ramp_up_failure"
                    result.ramp_up_final_rps = float(current_rps)
                    result.actual_rps = total / elapsed if elapsed > 0 else 0
                    logger.info("ramp_up_stopped", reason="failure_threshold", final_rps=current_rps, error_rate=error_rate)
                    break
            current_rps += step
            logger.info("ramp_up_step", current_rps=current_rps, window_requests=result_window.total_requests)

        if not result.stopped_reason:
            result.stopped_reason = "max_duration"
            result.ramp_up_final_rps = float(current_rps)
        result.actual_rps = result.total_requests / result.duration_sec if result.duration_sec > 0 else 0
        return result

    async def _run_until_failure(
        self,
        url_list: List[str],
        duration_sec_override: Optional[float],
        max_rps_override: Optional[int],
        progress_callback: Optional[ProgressCallback] = None,
    ) -> StressResult:
        """Run until error rate or consecutive failures hit threshold (target down)."""
        max_duration = duration_sec_override or self.cfg.until_failure_max_duration_sec
        effective_rps = max_rps_override if max_rps_override is not None else self._effective_max_rps()
        failure_ratio = self.cfg.failure_threshold_ratio
        consecutive_to_stop = self.cfg.consecutive_failures_to_stop
        scenario_uf = getattr(self.cfg, "scenario", "uniform")
        # In force scenario only stop on error rate (and max_duration), not on consecutive failures
        stop_on_consecutive = scenario_uf != "force"

        result = StressResult(duration_sec=max_duration, stress_mode="until_failure")
        start_time = time.perf_counter()
        end_time = start_time + max_duration
        auth_val_uf = getattr(self.cfg, "auth_header_value", None)
        use_session_uf = getattr(self.cfg, "use_session", False)
        progress_interval_uf = getattr(self.cfg, "progress_interval_sec", 3.0)
        shared_state_uf: Dict[str, int] = {"requests": 0, "errors": 0}
        stop_reason: List[str] = []

        async def run_until_condition() -> None:
            nonlocal result
            total_requests = 0
            total_responses = 0
            total_bytes_received = 0
            error_count = 0
            consecutive_failures = 0
            status_dist: dict[int, int] = {}
            timeline_buckets_uf: Dict[int, TimeBucket] = {}
            defense_events_uf: List[DefenseEvent] = []
            error_type_dist_uf: Dict[str, int] = defaultdict(int)
            rps_limit = effective_rps
            concurrent = (
                max(self.cfg.max_concurrent_cap, TURBO_MIN_CONCURRENT)
                if self.cfg.aggressive
                else self.cfg.max_concurrent
            )
            if self.portal_monitor:
                concurrent = min(concurrent, self.portal_monitor.connections)
            rps_window: List[float] = []
            lock = asyncio.Lock()
            active_count = 0
            desired_concurrent = concurrent
            connector = aiohttp.TCPConnector(limit=concurrent * 2, limit_per_host=concurrent)
            timeout_sec = request_timeout_for_scenario(self.cfg, scenario_uf)
            # Don't shorten timeout in force/connection_saturation (we want to hold connections)
            if self.cfg.aggressive and scenario_uf not in ("connection_saturation", "force"):
                timeout_sec = min(timeout_sec, 15)
            timeout = aiohttp.ClientTimeout(total=timeout_sec)
            cookie_jar_uf = aiohttp.CookieJar(unsafe=True) if use_session_uf else None

            def _bucket_key_uf(t: float) -> int:
                return int(t - start_time)

            def _get_bucket_uf(t: float) -> TimeBucket:
                k = _bucket_key_uf(t)
                if k not in timeline_buckets_uf:
                    timeline_buckets_uf[k] = TimeBucket(timestamp_sec=float(k))
                return timeline_buckets_uf[k]

            async def fetch_one(session: aiohttp.ClientSession, base_url: str, use_post: bool) -> None:
                nonlocal total_requests, total_responses, total_bytes_received, error_count, consecutive_failures, active_count
                while True:
                    async with lock:
                        if active_count < desired_concurrent:
                            active_count += 1
                            break
                    await asyncio.sleep(0.01)
                try:
                    if self._kill_switch or time.perf_counter() >= end_time or stop_reason:
                        return
                    now = time.perf_counter()
                    rps_window[:] = [t for t in rps_window if t > now - 1.0]
                    while rps_limit is not None and len(rps_window) >= rps_limit and not self._kill_switch and not stop_reason:
                        await asyncio.sleep(0.05)
                        now = time.perf_counter()
                        rps_window[:] = [t for t in rps_window if t > now - 1.0]
                    if self._kill_switch or now >= end_time or stop_reason:
                        return
                    rps_window.append(now)
                    total_requests += 1
                    shared_state_uf["requests"] = total_requests
                    url = url_with_scenario(base_url, scenario_uf)
                    headers = headers_for_scenario(random_headers(), scenario_uf, auth_header_value=auth_val_uf)
                    headers.update(get_custom_headers(self.cfg))
                    post_body_bytes_uf, post_content_type_uf = build_request_body(
                        self.cfg, base_url, use_post, scenario_uf, None
                    )
                    if use_post and post_content_type_uf and "Content-Type" not in headers:
                        headers["Content-Type"] = post_content_type_uf
                    t0 = time.perf_counter()
                    try:
                        if use_post:
                            async with session.post(url, headers=headers, data=post_body_bytes_uf or b"") as resp:
                                body = await resp.read()
                        else:
                            async with session.get(url, headers=headers) as resp:
                                body = await resp.read()
                        elapsed_ms = (time.perf_counter() - t0) * 1000.0
                        total_responses += 1
                        total_bytes_received += len(body)
                        status = resp.status
                        if self.portal_monitor:
                            self.portal_monitor.completed(status)
                        retry_after = resp.headers.get("Retry-After") if status in DEFENSE_STATUS_CODES else None
                        async with lock:
                            status_dist[status] = status_dist.get(status, 0) + 1
                            bucket = _get_bucket_uf(t0)
                            bucket.request_count += 1
                            bucket.total_response_time_ms += elapsed_ms
                            if 200 <= status < 300:
                                bucket.status_2xx += 1
                            elif 400 <= status < 500:
                                bucket.status_4xx += 1
                                error_type_dist_uf["4xx"] = error_type_dist_uf.get("4xx", 0) + 1
                            elif 500 <= status < 600:
                                bucket.status_5xx += 1
                                error_type_dist_uf["5xx"] = error_type_dist_uf.get("5xx", 0) + 1
                            if status == 429:
                                bucket.status_429 += 1
                            elif status == 503:
                                bucket.status_503 += 1
                            elif status == 403:
                                bucket.status_403 += 1
                            if status in DEFENSE_STATUS_CODES:
                                defense_events_uf.append(DefenseEvent(
                                    timestamp_sec=t0 - start_time,
                                    status_code=status,
                                    retry_after=retry_after,
                                    url=url[:500],
                                ))
                        consecutive_failures = 0
                    except asyncio.TimeoutError:
                        if self.portal_monitor:
                            self.portal_monitor.failures["timeout"] += 1
                        error_count += 1
                        shared_state_uf["errors"] = error_count
                        consecutive_failures += 1
                        async with lock:
                            error_type_dist_uf["timeout"] = error_type_dist_uf.get("timeout", 0) + 1
                            bucket = _get_bucket_uf(t0)
                            bucket.request_count += 1
                            bucket.error_count += 1
                            bucket.timeouts += 1
                        if stop_on_consecutive and consecutive_failures >= consecutive_to_stop:
                            stop_reason.append("consecutive_failures")
                    except Exception as e:
                        error_count += 1
                        shared_state_uf["errors"] = error_count
                        consecutive_failures += 1
                        kind = failure_kind(e)
                        if self.portal_monitor:
                            self.portal_monitor.failures[kind] += 1
                        async with lock:
                            error_type_dist_uf[kind] = error_type_dist_uf.get(kind, 0) + 1
                            bucket = _get_bucket_uf(t0)
                            bucket.request_count += 1
                            bucket.error_count += 1
                            if kind == "connection_reset":
                                bucket.connection_resets += 1
                            elif kind == "timeout":
                                bucket.timeouts += 1
                        if stop_on_consecutive and consecutive_failures >= consecutive_to_stop:
                            stop_reason.append("consecutive_failures")
                    # In force mode never stop on error rate; only user (Ctrl+C) or max_duration stops
                    allow_failure_stop = scenario_uf != "force"
                    if (
                        total_requests >= 100
                        and (error_count / total_requests) >= failure_ratio
                        and allow_failure_stop
                    ):
                        stop_reason.append("failure_threshold")
                finally:
                    async with lock:
                        active_count -= 1

            async def worker(session: aiohttp.ClientSession) -> None:
                idx = 0
                while not self._kill_switch and time.perf_counter() < end_time and not stop_reason:
                    base_url = url_list[idx % len(url_list)]
                    idx += 1
                    use_post = self.cfg.allow_post and random.random() < self.cfg.post_ratio
                    await fetch_one(session, base_url, use_post)

            async def progress_loop_uf() -> None:
                while not self._kill_switch and time.perf_counter() < end_time and not stop_reason:
                    await asyncio.sleep(progress_interval_uf)
                    now = time.perf_counter()
                    if now >= end_time:
                        break
                    elapsed = now - start_time
                    remaining = end_time - now
                    req = shared_state_uf["requests"]
                    err = shared_state_uf["errors"]
                    rps = req / elapsed if elapsed > 0 else 0.0
                    if progress_callback:
                        progress_callback(elapsed, max_duration, req, rps, err)

            worker_count = concurrent
            async with aiohttp.ClientSession(
                connector=connector, timeout=timeout, cookie_jar=cookie_jar_uf,
                trace_configs=[self.portal_monitor.trace()] if self.portal_monitor else None,
            ) as session:
                tasks_uf: List[asyncio.Task] = []
                if progress_callback:
                    tasks_uf.append(asyncio.create_task(progress_loop_uf()))
                workers = [asyncio.create_task(worker(session)) for _ in range(worker_count)]
                await self._await_workers(workers, end_time, stop_reason)
                for t in tasks_uf:
                    t.cancel()
                    try:
                        await t
                    except asyncio.CancelledError:
                        pass

            result.total_requests = total_requests
            result.total_responses = total_responses
            result.total_bytes_received = total_bytes_received
            result.error_count = error_count
            result.status_code_distribution = status_dist
            result.duration_sec = time.perf_counter() - start_time
            result.actual_rps = total_requests / result.duration_sec if result.duration_sec > 0 else 0
            self._assign_stop_reason(result, end_time, stop_reason)
            result.request_timeline = sorted(
                timeline_buckets_uf.values(), key=lambda b: b.timestamp_sec
            )[-MAX_TIMELINE_BUCKETS:]
            result.defense_events = defense_events_uf
            result.error_type_distribution = dict(error_type_dist_uf)
            result.scenario_type = getattr(self.cfg, "scenario", "uniform")
            from zirdeli.reporting.analysis import compute_breaking_point
            result.breaking_point = compute_breaking_point(result)

        await run_until_condition()
        return result

    async def _run_fixed_duration(
        self,
        url_list: List[str],
        duration_sec: float,
        max_rps: Optional[int],
        collect_into: Optional[StressResult] = None,
        inner_mode: Optional[str] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> StressResult:
        """Run stress for fixed duration (resource_aware or max_traffic). Supports scenario, session, auth, progress."""
        result = collect_into or StressResult(duration_sec=duration_sec)
        if collect_into is None:
            result.stress_mode = self.cfg.mode

        mode = inner_mode or self.cfg.mode
        if mode == "max_traffic" or self.cfg.aggressive:
            concurrent = max(self.cfg.max_concurrent_cap, TURBO_MIN_CONCURRENT if self.cfg.aggressive else 0)
            desired_concurrent_ref: List[int] = [concurrent]
        else:
            concurrent = self.cfg.max_concurrent
            desired_concurrent_ref = [self.cfg.min_concurrent]

        if self.portal_monitor:
            concurrent = min(concurrent, self.portal_monitor.connections)
        scenario = getattr(self.cfg, "scenario", "uniform")
        auth_val = getattr(self.cfg, "auth_header_value", None)
        use_session = getattr(self.cfg, "use_session", False)
        burst_sec = getattr(self.cfg, "scenario_burst_idle_burst_sec", 10.0)
        idle_sec = getattr(self.cfg, "scenario_burst_idle_idle_sec", 5.0)
        progress_interval = getattr(self.cfg, "progress_interval_sec", 3.0)
        idle_until_ref: List[float] = [0.0]  # burst_idle: when > 0, workers sleep until this time
        shared_state: Dict[str, int] = {"requests": 0, "errors": 0}

        check_interval = self.cfg.resource_check_interval_sec
        cpu_threshold = self.cfg.cpu_threshold_increase
        ram_threshold = self.cfg.ram_threshold_decrease
        max_concurrent_cap = self.cfg.max_concurrent_cap
        min_concurrent = self.cfg.min_concurrent

        total_requests = 0
        total_responses = 0
        total_bytes_sent = 0
        total_bytes_received = 0
        error_count = 0
        status_dist: dict[int, int] = {}
        start_time = time.perf_counter()
        end_time = start_time + duration_sec
        rps_window: List[float] = []
        lock = asyncio.Lock()
        active_count = 0
        timeline_buckets: Dict[int, TimeBucket] = {}
        defense_events: List[DefenseEvent] = []
        error_type_dist: Dict[str, int] = defaultdict(int)
        # Professional metrics tracking
        response_times: List[float] = []
        url_response_times: List[tuple] = []  # (url, ms) for slowest URLs
        failed_urls: List[str] = []
        kill_switch_enabled = self._effective_kill_switch()
        effective_max_rps = max_rps if max_rps is not None else self._effective_max_rps()
        connector = aiohttp.TCPConnector(limit=concurrent * 2, limit_per_host=concurrent)
        timeout_sec = request_timeout_for_scenario(self.cfg, scenario)
        if self.cfg.aggressive and scenario != "connection_saturation":
            timeout_sec = min(timeout_sec, 15)
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        cookie_jar = aiohttp.CookieJar(unsafe=True) if use_session else None
        scenario_spike_duration = getattr(self.cfg, "scenario_spike_duration_sec", 10.0) or 10.0
        scenario_spike_multiplier = getattr(self.cfg, "scenario_spike_multiplier", 3.0) or 3.0
        ramp_up_initial_rps = getattr(self.cfg, "ramp_up_initial_rps", 100) or 100

        def _bucket_key(t: float) -> int:
            return int(t - start_time)

        def _get_or_create_bucket(t: float) -> TimeBucket:
            k = _bucket_key(t)
            if k not in timeline_buckets:
                timeline_buckets[k] = TimeBucket(timestamp_sec=float(k))
            return timeline_buckets[k]

        async def fetch_one(session: aiohttp.ClientSession, base_url: str, use_post: bool) -> None:
            nonlocal total_requests, total_responses, total_bytes_sent, total_bytes_received, error_count, active_count
            while True:
                async with lock:
                    if active_count < desired_concurrent_ref[0]:
                        active_count += 1
                        break
                await asyncio.sleep(0.01)
            try:
                if scenario == "burst_idle" and idle_until_ref[0] > 0:
                    now = time.perf_counter()
                    if now < idle_until_ref[0]:
                        await asyncio.sleep(min(idle_until_ref[0] - now, 1.0))
                if self._kill_switch or time.perf_counter() >= end_time:
                    return
                now = time.perf_counter()
                elapsed = now - start_time
                # Time-dependent RPS limit for spike and gradual_ramp scenarios
                if scenario == "spike":
                    current_rps_limit = effective_rps_spike(
                        elapsed, scenario_spike_duration, effective_max_rps, scenario_spike_multiplier
                    )
                elif scenario == "gradual_ramp":
                    current_rps_limit = effective_rps_gradual_ramp(
                        elapsed, duration_sec, ramp_up_initial_rps, effective_max_rps
                    )
                else:
                    current_rps_limit = effective_max_rps
                rps_window[:] = [t for t in rps_window if t > now - 1.0]
                while current_rps_limit is not None and len(rps_window) >= current_rps_limit and not self._kill_switch:
                    await asyncio.sleep(0.05)
                    now = time.perf_counter()
                    rps_window[:] = [t for t in rps_window if t > now - 1.0]
                if self._kill_switch or now >= end_time:
                    return
                rps_window.append(now)
                total_requests += 1
                shared_state["requests"] = total_requests
                url = url_with_scenario(base_url, scenario)
                headers = headers_for_scenario(random_headers(), scenario, auth_header_value=auth_val)
                headers.update(get_custom_headers(self.cfg))
                post_body_bytes, post_content_type = build_request_body(
                    self.cfg, base_url, use_post, scenario, None
                )
                if use_post and post_content_type and "Content-Type" not in headers:
                    headers["Content-Type"] = post_content_type
                # Estimate bytes sent (request line + headers + body)
                method = "POST" if use_post else "GET"
                req_size_estimate = len(f"{method} {url} HTTP/1.1\r\n") + sum(len(f"{k}: {v}\r\n") for k, v in headers.items()) + 4
                if use_post and post_body_bytes:
                    req_size_estimate += len(post_body_bytes)
                t0 = time.perf_counter()
                try:
                    if use_post:
                        async with session.post(url, headers=headers, data=post_body_bytes or b"") as resp:
                            body = await resp.read()
                    else:
                        async with session.get(url, headers=headers) as resp:
                            body = await resp.read()
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    total_responses += 1
                    total_bytes_sent += req_size_estimate
                    total_bytes_received += len(body)
                    status = resp.status
                    if self.portal_monitor:
                        self.portal_monitor.completed(status)
                    retry_after = resp.headers.get("Retry-After") if status in DEFENSE_STATUS_CODES else None
                    async with lock:
                        status_dist[status] = status_dist.get(status, 0) + 1
                        bucket = _get_or_create_bucket(t0)
                        bucket.request_count += 1
                        bucket.total_response_time_ms += elapsed_ms
                        # Track response times (sampled to avoid memory issues)
                        if len(response_times) < 100000:
                            response_times.append(elapsed_ms)
                        # Track URL response times for slowest URLs (sampled)
                        if len(url_response_times) < 1000:
                            url_response_times.append((base_url, elapsed_ms))
                        if 200 <= status < 300:
                            bucket.status_2xx += 1
                        elif 400 <= status < 500:
                            bucket.status_4xx += 1
                            error_type_dist["4xx"] = error_type_dist.get("4xx", 0) + 1
                        elif 500 <= status < 600:
                            bucket.status_5xx += 1
                            error_type_dist["5xx"] = error_type_dist.get("5xx", 0) + 1
                        if status == 429:
                            bucket.status_429 += 1
                        elif status == 503:
                            bucket.status_503 += 1
                        elif status == 403:
                            bucket.status_403 += 1
                        if status in DEFENSE_STATUS_CODES:
                            defense_events.append(DefenseEvent(
                                timestamp_sec=t0 - start_time,
                                status_code=status,
                                retry_after=retry_after,
                                url=url[:500],
                            ))
                except asyncio.TimeoutError:
                    if self.portal_monitor:
                        self.portal_monitor.failures["timeout"] += 1
                    error_count += 1
                    shared_state["errors"] = error_count
                    async with lock:
                        error_type_dist["timeout"] = error_type_dist.get("timeout", 0) + 1
                        bucket = _get_or_create_bucket(t0)
                        bucket.request_count += 1
                        bucket.error_count += 1
                        bucket.timeouts += 1
                        # Track failed URL (capped)
                        if len(failed_urls) < 100:
                            failed_urls.append(base_url)
                except Exception as e:
                    error_count += 1
                    shared_state["errors"] = error_count
                    kind = failure_kind(e)
                    if self.portal_monitor:
                        self.portal_monitor.failures[kind] += 1
                    async with lock:
                        error_type_dist[kind] = error_type_dist.get(kind, 0) + 1
                        bucket = _get_or_create_bucket(t0)
                        bucket.request_count += 1
                        bucket.error_count += 1
                        if kind == "connection_reset":
                            bucket.connection_resets += 1
                        elif kind == "timeout":
                            bucket.timeouts += 1
                        # Track failed URL (capped)
                        if len(failed_urls) < 100:
                            failed_urls.append(base_url)
                    logger.debug("stress_request_error", url=url, error=str(e))
            finally:
                async with lock:
                    active_count -= 1

        async def worker(session: aiohttp.ClientSession) -> None:
            idx = 0
            while not self._kill_switch and time.perf_counter() < end_time:
                base_url = url_list[idx % len(url_list)]
                idx += 1
                use_post = self.cfg.allow_post and random.random() < self.cfg.post_ratio
                await fetch_one(session, base_url, use_post)

        async def burst_idle_cycle() -> None:
            """Alternate burst then idle when scenario is burst_idle."""
            while not self._kill_switch and time.perf_counter() < end_time:
                await asyncio.sleep(burst_sec)
                if self._kill_switch or time.perf_counter() >= end_time:
                    break
                idle_until_ref[0] = time.perf_counter() + idle_sec
                await asyncio.sleep(idle_sec)
                idle_until_ref[0] = 0.0

        async def progress_loop() -> None:
            """Periodic progress callback with ETA and request count."""
            while not self._kill_switch and time.perf_counter() < end_time:
                await asyncio.sleep(progress_interval)
                now = time.perf_counter()
                if now >= end_time:
                    break
                elapsed = now - start_time
                remaining = end_time - now
                req = shared_state["requests"]
                err = shared_state["errors"]
                rps = req / elapsed if elapsed > 0 else 0.0
                if progress_callback:
                    progress_callback(elapsed, duration_sec, req, rps, err)

        async def resource_loop() -> None:
            while not self._kill_switch and time.perf_counter() < end_time:
                await asyncio.sleep(check_interval)
                t = time.perf_counter()
                if t >= end_time:
                    break
                snap = take_snapshot(t - start_time)
                result.resource_snapshots.append(snap)
                if kill_switch_enabled and snap.ram_percent > 95:
                    self.trigger_kill_switch()
                    result.kill_switch_triggered = True
                    break
                # Dynamic concurrency only in resource_aware mode
                if mode == "resource_aware":
                    current = desired_concurrent_ref[0]
                    if should_decrease_concurrency(snap.ram_percent, ram_threshold) and current > min_concurrent:
                        desired_concurrent_ref[0] = max(min_concurrent, current - 10)
                        logger.info("concurrency_decreased", concurrent=desired_concurrent_ref[0], ram=snap.ram_percent)
                    elif should_increase_concurrency(snap.cpu_percent, snap.ram_percent, cpu_threshold) and current < max_concurrent_cap:
                        desired_concurrent_ref[0] = min(max_concurrent_cap, current + 10)
                        logger.info("concurrency_increased", concurrent=desired_concurrent_ref[0], cpu=snap.cpu_percent)

        worker_count = concurrent
        async with aiohttp.ClientSession(
            connector=connector, timeout=timeout, cookie_jar=cookie_jar,
            trace_configs=[self.portal_monitor.trace()] if self.portal_monitor else None,
        ) as session:
            resource_task = asyncio.create_task(resource_loop())
            tasks: List[asyncio.Task] = [resource_task]
            if scenario == "burst_idle":
                tasks.append(asyncio.create_task(burst_idle_cycle()))
            if progress_callback:
                tasks.append(asyncio.create_task(progress_loop()))
            workers = [asyncio.create_task(worker(session)) for _ in range(worker_count)]
            await self._await_workers(workers, end_time)
            for t in tasks:
                t.cancel()
                try:
                    await t
                except asyncio.CancelledError:
                    pass

        elapsed = time.perf_counter() - start_time
        if progress_callback:
            progress_callback(elapsed, duration_sec, total_requests, total_requests / elapsed if elapsed > 0 else 0.0, error_count)
        if collect_into is None:
            result.total_requests = total_requests
            result.total_responses = total_responses
            result.total_bytes_sent = total_bytes_sent
            result.total_bytes_received = total_bytes_received
            result.duration_sec = elapsed
            result.actual_rps = total_requests / elapsed if elapsed > 0 else 0.0
            result.error_count = error_count
            result.status_code_distribution = status_dist
            result.request_timeline = sorted(
                timeline_buckets.values(), key=lambda b: b.timestamp_sec
            )[-MAX_TIMELINE_BUCKETS:]
            result.defense_events = defense_events
            result.error_type_distribution = dict(error_type_dist)
            result.scenario_type = getattr(self.cfg, "scenario", "uniform")
            
            # Calculate professional performance metrics
            from zirdeli.utils.metrics import calculate_percentiles, calculate_apdex, get_slowest_urls, sample_values
            
            # Sample response times if too many
            sampled_times = sample_values(response_times, max_samples=10000)
            result.response_times_ms = sampled_times
            
            if sampled_times:
                percentiles = calculate_percentiles(sampled_times)
                result.percentile_p50_ms = round(percentiles.get("p50", 0.0), 2)
                result.percentile_p95_ms = round(percentiles.get("p95", 0.0), 2)
                result.percentile_p99_ms = round(percentiles.get("p99", 0.0), 2)
                result.min_response_time_ms = round(percentiles.get("min", 0.0), 2)
                result.max_response_time_ms = round(percentiles.get("max", 0.0), 2)
                result.avg_response_time_ms = round(percentiles.get("avg", 0.0), 2)
                
                # Calculate Apdex score
                apdex_threshold = getattr(self.cfg, "apdex_threshold_ms", 500.0) or 500.0
                result.apdex_score = calculate_apdex(sampled_times, apdex_threshold)
                result.apdex_threshold_ms = apdex_threshold
            
            # Track failed and slowest URLs
            result.failed_urls = failed_urls[:100]
            result.slowest_urls = get_slowest_urls(url_response_times, top_n=10)
            
            from zirdeli.reporting.analysis import compute_breaking_point
            result.breaking_point = compute_breaking_point(result)
            self._assign_stop_reason(result, end_time)
        logger.info(
            "stress_complete",
            total_requests=total_requests,
            actual_rps=total_requests / elapsed if elapsed > 0 else 0,
            duration_sec=elapsed,
            kill_switch=result.kill_switch_triggered,
        )
        return result
