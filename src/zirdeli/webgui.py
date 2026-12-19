"""Local performance checks, stress runs, and report downloads."""

import asyncio
import json
import re
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from aiohttp import ClientError, ClientSession, ClientTimeout, DummyCookieJar, web
from yarl import URL

from zirdeli.config import AppConfig
from zirdeli.constants import VERSION
from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.pipeline import apply_stress_flags
from zirdeli.portal_monitor import MAX_PORTAL_RPS, PortalMonitor
from zirdeli.reporting import ReportContext, ReportGenerator
from zirdeli.reporting.pdf_report import materialize_pdf
from zirdeli.scoring.models import RankedURL
from zirdeli.storage.portal_index import PortalIndex
from zirdeli.stress import StressEngine
from zirdeli.stress.models import StressResult, TimeBucket
from zirdeli.utils.metrics import calculate_apdex, calculate_percentiles
from zirdeli.utils.transport import failure_kind

HOST = "127.0.0.1"
PORT = 8765
MIN_COUNT = 1
MAX_COUNT = 10000
MIN_SECONDS = 1
MAX_SECONDS = 86400
DEFAULT_SECONDS = 60
ASSETS = Path(__file__).with_name("portal")
REPORT = re.compile(r"report_[a-z0-9_.-]+_\d{8}_\d{6}\.(json|html|pdf)")
STEM = re.compile(r"report_[a-z0-9_.-]+_\d{8}_\d{6}")


def target_url(value: str) -> URL:
    """Accept any http(s) target. Reject the portal itself and embedded credentials."""
    if not isinstance(value, str) or not value:
        raise ValueError
    url = URL(value)
    host = (url.raw_host or "").rstrip(".").lower()
    if (
        url.scheme not in {"http", "https"}
        or not host
        or url.raw_user is not None
        or url.raw_password is not None
        or url.port == 0
        or (host in {HOST, "localhost"} and url.port == PORT)
    ):
        raise ValueError
    return url.with_fragment(None)


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def report_paths(directory: Path, name: str) -> list[Path]:
    """Real HTML, JSON, and PDF files for one report. Symlinks and other names are rejected."""
    if not isinstance(name, str) or not REPORT.fullmatch(name):
        raise ValueError
    stem = name.rsplit(".", 1)[0]
    if not STEM.fullmatch(stem):
        raise ValueError
    root = directory.resolve()
    found: list[Path] = []
    for suffix in (".html", ".json", ".pdf"):
        path = directory / f"{stem}{suffix}"
        if path.is_symlink() or not path.is_file() or not REPORT.fullmatch(path.name):
            continue
        if not path.resolve().is_relative_to(root):
            continue
        found.append(path)
    return found


def run_options(data: object) -> tuple[URL, int | None, int, bool, bool]:
    """Return url, request count, seconds, force, aggressive. Count is unused for stress modes."""
    if not isinstance(data, dict) or data.get("consent") is not True:
        raise ValueError
    url = target_url(data["url"])
    force = data.get("force", False)
    aggressive = data.get("aggressive", False)
    if type(force) is not bool or type(aggressive) is not bool:
        raise ValueError
    seconds = data.get("seconds", DEFAULT_SECONDS)
    if type(seconds) is not int or not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ValueError
    if force or aggressive:
        return url, None, seconds, force, aggressive
    count = data["count"]
    if type(count) is not int or not MIN_COUNT <= count <= MAX_COUNT:
        raise ValueError
    return url, count, seconds, force, aggressive


def portal_stress_config(
    base: AppConfig, *, force: bool, aggressive: bool, target: str, seconds: int
) -> AppConfig:
    """Copy config, apply CLI force/aggressive flags, then cap the run at seconds."""
    config = base.model_copy(deep=True)
    apply_stress_flags(
        config,
        aggressive=True if aggressive else None,
        force=force,
        target=target,
    )
    config.stress.progress_interval_sec = 1.0
    config.stress.warm_up_duration_sec = 0.0
    config.stress.duration_sec = float(seconds)
    config.stress.until_failure_max_duration_sec = float(seconds)
    return config


def _done(result: StressResult, user_stop: bool, report: dict | None = None) -> dict:
    payload = {
        "done": True,
        "requests": result.total_requests,
        "responses": result.total_responses,
        "errors": result.error_count,
        "rps": round(result.actual_rps, 2),
        "avg": round(result.avg_response_time_ms, 2),
        "stopped": "user" if user_stop else result.stopped_reason,
    }
    if report is not None:
        payload["report"] = report
    return payload


def _live_snapshot(page: PageMetrics, errors: int, started: float) -> dict:
    """Running totals for a gentle check. Same percentile and Apdex math as the report."""
    elapsed = max(monotonic() - started, 1e-9)
    stats = calculate_percentiles(page.response_times_ms)
    return {
        "requests": page.requests_sent,
        "responses": page.responses_received,
        "errors": errors,
        "bytes_received": page.bytes_received,
        "elapsed": round(elapsed, 2),
        "rps": round(page.requests_sent / elapsed, 2),
        "status_codes": {str(code): count for code, count in page.status_code_distribution.items()},
        "min": round(stats["min"], 2),
        "avg": round(stats["avg"], 2),
        "max": round(stats["max"], 2),
        "p50": round(stats["p50"], 2),
        "p95": round(stats["p95"], 2),
        "p99": round(stats["p99"], 2),
        "apdex": calculate_apdex(page.response_times_ms),
    }


def _saved_report(
    context: ReportContext, directory: Path, index: PortalIndex | None = None
) -> dict:
    """Write the report files and return the same JSON the download contains."""
    written = ReportGenerator(directory).generate_all(context)
    path = written["json"]
    text = path.read_text(encoding="utf-8")
    if index is not None:
        try:
            index.store(path, text)
        except (OSError, sqlite3.Error, ValueError, json.JSONDecodeError):
            pass
    return json.loads(text)


async def measure(
    url: URL,
    count: int,
    seconds: int,
    directory: Path,
    stream: web.StreamResponse,
    observer=None,
    monitor=None,
) -> ReportContext:
    monitor = monitor or PortalMonitor(seconds, 1)
    start = utc_now()
    started = monotonic()
    deadline = started + seconds
    timeline = []
    page = PageMetrics(url=str(url))
    crawl = CrawlResult(str(url), [str(url)])
    async with ClientSession(
        timeout=ClientTimeout(total=5),
        cookie_jar=DummyCookieJar(),
        auto_decompress=False,
        trace_configs=[monitor.trace()],
    ) as session:
        try:
            async with asyncio.timeout(seconds) as guard:

                def interrupt():
                    if not guard.expired():
                        guard.reschedule(asyncio.get_running_loop().time())

                monitor.interrupt = interrupt
                for _ in range(count):
                    if monitor.reason:
                        break
                    if monotonic() >= deadline:
                        monitor.reason = "duration"
                        break
                    before = monotonic()
                    page.requests_sent += 1
                    status = 0
                    size = 0
                    failure = None
                    try:
                        async with session.get(url, allow_redirects=False) as response:
                            async for chunk in response.content.iter_chunked(65536):
                                size += len(chunk)
                                if size > 4 * 1024 * 1024:
                                    raise ValueError("body too large")
                            status = response.status
                            page.bytes_received += size
                            page.responses_received += 1
                            monitor.completed(status)
                            codes = page.status_code_distribution
                            codes[status] = codes.get(status, 0) + 1
                    except (ClientError, TimeoutError, ValueError) as exc:
                        failure = "body_limit" if isinstance(exc, ValueError) else failure_kind(exc)
                        monitor.failures[failure] += 1
                        size = 0
                    elapsed = round((monotonic() - before) * 1000, 2)
                    if status:
                        page.response_times_ms.append(elapsed)
                    if not status or status >= 400:
                        crawl.errors.append(
                            f"{url} HTTP {status}" if status else f"{url} request failed"
                        )
                    timeline.append(
                        TimeBucket(
                            timestamp_sec=round(before - started, 3),
                            request_count=1,
                            error_count=int(not status),
                            total_response_time_ms=elapsed if status else 0,
                            status_2xx=int(200 <= status < 300),
                            status_4xx=int(400 <= status < 500),
                            status_5xx=int(500 <= status < 600),
                            status_429=int(status == 429),
                            status_503=int(status == 503),
                            status_403=int(status == 403),
                            timeouts=int(failure == "timeout"),
                            connection_resets=int(failure == "connection_reset"),
                        )
                    )
                    event = {
                        "status": status,
                        "ms": elapsed,
                        "bytes": size if status else 0,
                        "live": _live_snapshot(page, len(crawl.errors), started),
                        "client_metrics": monitor.snapshot(),
                    }
                    monitor.last_write = monotonic()
                    await send_event(stream, event)
                    if observer is not None:
                        observer(event)
                    if crawl.errors or page.requests_sent == count:
                        break
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        monitor.reason = "duration"
                        break
                    await asyncio.sleep(min(1, remaining))
        except TimeoutError:
            monitor.reason = monitor.reason or "duration"
        except asyncio.CancelledError:
            if not monitor.reason and monotonic() < monitor.deadline:
                raise
            monitor.reason = monitor.reason or "duration"
        except OSError:
            monitor.reason = monitor.reason or "disconnected"
        finally:
            monitor.interrupt = None
    duration = monotonic() - started
    stats = calculate_percentiles(page.response_times_ms)
    result = StressResult(
        stress_mode="local",
        request_timeline=timeline,
        response_times_ms=page.response_times_ms,
        total_requests=page.requests_sent,
        total_responses=page.responses_received,
        total_bytes_received=page.bytes_received,
        error_count=len(crawl.errors),
        status_code_distribution=page.status_code_distribution,
        duration_sec=duration,
        actual_rps=page.requests_sent / duration,
        avg_response_time_ms=stats["avg"],
        min_response_time_ms=stats["min"],
        max_response_time_ms=stats["max"],
        percentile_p50_ms=stats["p50"],
        percentile_p95_ms=stats["p95"],
        percentile_p99_ms=stats["p99"],
        apdex_score=calculate_apdex(page.response_times_ms),
        error_type_distribution=dict(monitor.failures),
        stopped_reason=monitor.reason,
    )
    return ReportContext(
        crawl,
        [],
        result,
        str(url),
        directory,
        start,
        utc_now(),
        client_metrics=monitor.snapshot(final=True),
    )


async def relay_stress(
    engine, url: URL, seconds: int, directory: Path, stream, observer=None, monitor=None
) -> ReportContext:
    """Run one URL through the stress engine and stream progress events."""
    start = utc_now()
    if monitor is None:
        monitor = PortalMonitor(seconds, engine.config.stress.max_rps)
    monitor.interrupt = engine.trigger_kill_switch
    engine.portal_monitor = monitor
    queue: asyncio.Queue = asyncio.Queue()

    def progress(elapsed: float, _total: float, requests: int, rps: float, errors: int) -> None:
        queue.put_nowait(
            {
                "requests": requests,
                "responses": monitor.responses,
                "client_metrics": monitor.snapshot(),
                "errors": errors,
                "rps": round(float(rps), 2),
                "elapsed": round(float(elapsed), 1),
            }
        )

    ranked = RankedURL(
        url=str(url),
        rank=1,
        score=0.0,
        amplification_ratio=0.0,
        bytes_received=0,
        stable_200=False,
    )
    task = asyncio.create_task(
        engine.run([ranked], duration_sec=seconds, max_rps=monitor.rate, progress_callback=progress)
    )
    try:
        while not task.done() or not queue.empty():
            try:
                event = await asyncio.wait_for(queue.get(), 0.25)
                monitor.last_write = monotonic()
                await send_event(stream, event)
                if observer is not None:
                    observer(event)
            except TimeoutError:
                continue
    except (ConnectionError, OSError, RuntimeError):
        monitor.stop("disconnected")
    finally:
        if not task.done():
            monitor.stop("disconnected")
        monitor.interrupt = None
        result = await task
    if monitor.reason and result.stopped_reason in ("", "user", "duration", "max_duration"):
        result.stopped_reason = monitor.reason
    return ReportContext(
        CrawlResult(str(url), [str(url)]),
        [],
        result,
        str(url),
        directory,
        start,
        utc_now(),
        client_metrics=monitor.snapshot(final=True),
    )


async def send_event(stream, event):
    await stream.write((json.dumps(event) + "\n").encode())


def _quiet(action, *args) -> None:
    """Indexing must not change the outcome of a run."""
    try:
        action(*args)
    except (OSError, sqlite3.Error, TypeError, ValueError):
        return


def create_app(directory: Path, config: AppConfig | None = None) -> web.Application:
    base = config or AppConfig()
    index = PortalIndex(directory)
    lock = asyncio.Lock()
    active = None

    @web.middleware
    async def protect(request, handler):
        if request.host != f"{HOST}:{PORT}":
            raise web.HTTPForbidden()
        if request.method == "POST" and (
            request.headers.get("Origin") != f"http://{HOST}:{PORT}"
            or request.content_type != "application/json"
        ):
            raise web.HTTPForbidden()
        return await handler(request)

    async def headers(request, response):
        response.headers.update(
            {
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": response.headers.get("Cache-Control", "no-store"),
            }
        )

    template = (ASSETS / "index.html").read_text(encoding="utf-8")
    home = template.replace("<!--version-->", f"v{VERSION}")

    async def asset(request):
        if request.path == "/":
            return web.Response(text=home, content_type="text/html")
        return web.FileResponse(ASSETS / request.path[1:], headers={"Cache-Control": "no-cache"})

    def available(path):
        return REPORT.fullmatch(path.name) and not path.is_symlink() and path.is_file()

    async def reports(request):
        files = [p for p in directory.glob("report_*") if available(p)]
        names = [p.name for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)]
        return web.json_response(
            {"version": VERSION, "files": names, "duration_sec": base.stress.duration_sec}
        )

    async def catalog(request):
        await asyncio.to_thread(index.sync)
        return web.json_response({"version": VERSION, "runs": index.runs()})

    async def catalog_document(request):
        name = request.match_info["name"]
        if not STEM.fullmatch(name):
            raise web.HTTPNotFound()
        body = index.document(name)
        if body is None:
            raise web.HTTPNotFound()
        return web.Response(text=body, content_type="application/json")

    async def delete_report(request):
        if lock.locked():
            raise web.HTTPConflict()
        try:
            data = await request.json()
            name = data["name"] if isinstance(data, dict) else None
            paths = report_paths(directory, name)
        except (ValueError, TypeError, KeyError):
            raise web.HTTPBadRequest()
        if not paths:
            raise web.HTTPNotFound()
        deleted = []
        for path in paths:
            if path.is_symlink() or not path.is_file():
                continue
            path.unlink(missing_ok=True)
            deleted.append(path.name)
        if not deleted:
            raise web.HTTPNotFound()
        _quiet(index.forget, paths[0].name.rsplit(".", 1)[0])
        return web.json_response({"deleted": deleted})

    async def download(request):
        name = request.match_info["name"]
        path = directory / name
        if not REPORT.fullmatch(name):
            raise web.HTTPNotFound()
        if name.endswith(".pdf") and (path.is_symlink() or not path.is_file()):
            try:
                await asyncio.to_thread(materialize_pdf, directory, name)
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                raise web.HTTPNotFound()
        if not available(path):
            raise web.HTTPNotFound()
        return web.FileResponse(
            directory / name,
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
            },
        )

    async def stop(request):
        token = request.headers.get("X-Run-Id")
        if not active or (token and token != active[0]):
            raise web.HTTPConflict()
        active[1].stop()
        return web.json_response({"stopping": True})

    async def watch(request, stream, monitor):
        while not monitor.reason:
            await asyncio.sleep(0.25)
            if request.transport is None or request.transport.is_closing():
                monitor.stop("disconnected")
                return
            if monotonic() >= monitor.deadline:
                monitor.stop("duration")
                return
            if monotonic() - monitor.last_write >= 1.25:
                monitor.last_write = monotonic()
                try:
                    await send_event(
                        stream, {"telemetry": True, "client_metrics": monitor.snapshot()}
                    )
                except (ConnectionError, OSError, RuntimeError):
                    monitor.stop("disconnected")

    async def run(request):
        nonlocal active
        try:
            data = await request.json()
            url, count, seconds, force, aggressive = run_options(data)
            rate = data.get("max_rps", MAX_PORTAL_RPS)
            if type(rate) is not int or not 1 <= rate <= MAX_PORTAL_RPS:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise web.HTTPBadRequest()
        if lock.locked():
            raise web.HTTPConflict()
        async with lock:
            token = secrets.token_hex(16)
            mode = "force" if force else "aggressive" if aggressive else "measure"
            cap = min(base.stress.max_rps, rate) if force or aggressive else 1
            monitor = PortalMonitor(seconds, cap)
            stream = web.StreamResponse(
                headers={"Content-Type": "application/x-ndjson", "X-Run-Id": token}
            )
            await stream.prepare(request)
            active = (token, monitor)
            _quiet(index.begin, str(url), mode)

            def observer(event):
                _quiet(index.observe, event)

            watcher = asyncio.create_task(watch(request, stream, monitor))
            try:
                try:
                    if force or aggressive:
                        engine = StressEngine(
                            portal_stress_config(
                                base,
                                force=force,
                                aggressive=aggressive,
                                target=str(url),
                                seconds=seconds,
                            )
                        )
                        collection = relay_stress(
                            engine, url, seconds, directory, stream, observer, monitor
                        )
                    else:
                        assert count is not None
                        collection = measure(
                            url, count, seconds, directory, stream, observer, monitor
                        )
                    # aiohttp may cancel the handler directly on a client disconnect.
                    # Let the collector finish its partial snapshot before saving.
                    task = asyncio.create_task(collection)
                    try:
                        context = await asyncio.shield(task)
                    except asyncio.CancelledError:
                        monitor.stop("disconnected")
                        context = await task
                finally:
                    active = None
                    watcher.cancel()
                    await asyncio.gather(watcher, return_exceptions=True)
                report = await asyncio.to_thread(_saved_report, context, directory, index)
                try:
                    await send_event(
                        stream, _done(context.stress_result, monitor.reason == "user", report)
                    )
                except (ConnectionError, OSError, RuntimeError):
                    pass
            finally:
                _quiet(index.end)
            return stream

    async def stop_on_shutdown(_app):
        if active:
            active[1].stop("shutdown")

    async def close_index(_app):
        index.close()

    app = web.Application(middlewares=[protect], client_max_size=4096)
    app.on_response_prepare.append(headers)
    app.on_shutdown.append(stop_on_shutdown)
    app.on_cleanup.append(close_index)
    for route in ("/", "/style.css", "/app.js", "/logo.svg"):
        app.router.add_get(route, asset)
    app.router.add_get("/reports", reports)
    app.router.add_get("/api/runs", catalog)
    app.router.add_get("/api/runs/{name}", catalog_document)
    app.router.add_post("/reports/delete", delete_report)
    app.router.add_get("/reports/{name}", download)
    app.router.add_post("/run", run)
    app.router.add_post("/stop", stop)
    return app


def serve(config_path: Path | None = None) -> None:
    config = AppConfig.from_file(config_path)
    web.run_app(create_app(config.reporting.output_dir, config), host=HOST, port=PORT)
