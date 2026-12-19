import asyncio
import json
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from zirdeli.__main__ import main
from zirdeli.config import AppConfig
from zirdeli.constants import VERSION
from zirdeli.storage.portal_index import PortalIndex
from zirdeli.stress import StressEngine
from zirdeli.stress.models import StressResult
from zirdeli.webgui import (
    HOST,
    PORT,
    _done,
    _saved_report,
    create_app,
    measure,
    portal_stress_config,
    relay_stress,
    report_paths,
    run_options,
    target_url,
)


def test_portal_without_target(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["zirdeli", "--webgui"])
    with patch("zirdeli.webgui.serve") as serve:
        main()
        serve.assert_called_once_with(None)


def test_portal_rejects_unused_flags(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["zirdeli", "--webgui", "--fresh"])
    with pytest.raises(SystemExit):
        main()


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/health",
        "http://192.168.1.20:8080/api",
        "http://127.0.0.1.evil.test/path",
    ],
)
def test_target_accepts_remote_and_lan(url):
    assert str(target_url(url)) == url


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/",
        "http://localhost@other.test",
        "http://localhost:8765/",
        "http://127.0.0.1:8765/run",
        "http://user@example.com",
        "http://:80/",
    ],
)
def test_target_restrictions(url):
    with pytest.raises(ValueError):
        target_url(url)


@pytest.mark.parametrize("status", [200, 503])
async def test_measurement_and_reports(tmp_path, status):
    target = target_url("http://localhost:8080/test")
    assert str(target) == "http://localhost:8080/test"
    stream = AsyncMock()
    response = MagicMock(status=status)
    response.content.iter_chunked.return_value.__aiter__.return_value = [b"ok"]
    with patch("zirdeli.webgui.ClientSession") as client:
        session = client.return_value.__aenter__.return_value = MagicMock()
        session.get.return_value.__aenter__.return_value = response
        context = await measure(target, 1 if status == 200 else 5, 60, tmp_path, stream)
        session.get.assert_called_once_with(target, allow_redirects=False)
    event = json.loads(stream.write.call_args.args[0])
    assert event["status"] == status
    assert event["bytes"] == 2
    assert event["live"]["requests"] == 1
    assert event["live"]["status_codes"] == {str(status): 1}
    report = _saved_report(context, tmp_path)
    done = _done(context.stress_result, False, report)
    assert done["report"]["stress"]["total_requests"] == 1
    assert report["stress"]["total_requests"] == 1
    assert report["stress"]["error_count"] == int(status == 503)
    assert next(tmp_path.glob("*.html")).stat().st_size


async def test_measure_stops_when_time_limit_is_reached(tmp_path):
    target = target_url("http://localhost:8080/test")
    stream = AsyncMock()
    response = MagicMock(status=200)
    response.content.iter_chunked.return_value.__aiter__.return_value = [b"ok"]
    with patch("zirdeli.webgui.ClientSession") as client:
        session = client.return_value.__aenter__.return_value = MagicMock()
        session.get.return_value.__aenter__.return_value = response
        context = await measure(target, 100, 1, tmp_path, stream)
    assert context.stress_result.total_requests == 1
    assert context.stress_result.stopped_reason == "duration"
    assert context.stress_result.duration_sec < 2.5
    url, count, seconds, force, aggressive = run_options(
        {"consent": True, "url": "https://example.com/health", "count": 500, "seconds": 90}
    )
    assert str(url) == "https://example.com/health"
    assert count == 500
    assert seconds == 90
    assert force is False
    assert aggressive is False
    _, top, _, _, _ = run_options(
        {"consent": True, "url": "https://example.com/health", "count": 10000}
    )
    assert top == 10000
    for bad in (0, 10001, True, 1.5, "10"):
        with pytest.raises(ValueError):
            run_options({"consent": True, "url": "https://example.com/health", "count": bad})
    for bad in (0, 86401, True, 1.5):
        with pytest.raises(ValueError):
            run_options(
                {"consent": True, "url": "https://example.com/health", "count": 1, "seconds": bad}
            )


def test_run_options_stress_flags():
    url, count, seconds, force, aggressive = run_options(
        {"consent": True, "url": "http://localhost:8080/health", "force": True}
    )
    assert seconds == 60
    assert str(url) == "http://localhost:8080/health"
    assert count is None
    assert force is True
    assert aggressive is False
    with pytest.raises(ValueError):
        run_options(
            {"consent": True, "url": "http://127.0.0.1:9/", "aggressive": 1, "count": 1}
        )
    with pytest.raises(KeyError):
        run_options({"consent": True, "url": "http://127.0.0.1:9/"})


def test_portal_stress_config_matches_cli():
    base = AppConfig()
    forced = portal_stress_config(
        base, force=True, aggressive=False, target="http://127.0.0.1/", seconds=90
    )
    assert forced.stress.mode == "until_failure"
    assert forced.stress.aggressive is True
    assert forced.stress.scenario == "force"
    assert forced.stress.duration_sec == 90
    assert forced.stress.until_failure_max_duration_sec == 90
    assert forced.stress.warm_up_duration_sec == 0
    assert forced.stress.consecutive_failures_to_stop == 150
    assert forced.stress.scenario_connection_hold_sec == 45
    assert forced.stress.request_timeout_sec == 45
    assert forced.stress.progress_interval_sec == 1
    turbo = portal_stress_config(
        base, force=False, aggressive=True, target="http://127.0.0.1/", seconds=60
    )
    assert turbo.stress.mode == "resource_aware"
    assert turbo.stress.aggressive is True
    assert turbo.stress.scenario == "uniform"
    assert base.stress.aggressive is False
    assert base.stress.scenario == "uniform"
    assert base.stress.progress_interval_sec == 3


_seen = {"configs": [], "urls": [], "wait": False, "gate": None, "started": None}


class _Engine:
    def __init__(self, config=None):
        self.config = config
        _seen["configs"].append(config)

    def trigger_kill_switch(self):
        if _seen["gate"] is not None:
            _seen["gate"].set()

    async def run(self, urls, duration_sec=None, max_rps=None, progress_callback=None):
        _seen["urls"] = [item.url for item in urls]
        if progress_callback:
            progress_callback(1.0, 60.0, 4, 4.0, 1)
        if _seen["started"] is not None:
            _seen["started"].set()
        if _seen["wait"]:
            await _seen["gate"].wait()
        return StressResult(
            stress_mode=self.config.stress.mode,
            total_requests=4,
            error_count=1,
            actual_rps=4,
            avg_response_time_ms=9,
            duration_sec=1,
            stopped_reason="duration",
        )


def _lines(text):
    return [json.loads(line) for line in text.splitlines() if line]


async def test_portal_measurement_matches_local_responses_and_saved_report(tmp_path):
    received = []

    async def endpoint(request):
        received.append(request.path)
        return web.Response(status=200 if len(received) == 1 else 503, text="ok")

    fixture = web.Application()
    fixture.router.add_get("/check", endpoint)
    headers = {"Host": f"{HOST}:{PORT}", "Origin": f"http://{HOST}:{PORT}"}
    async with (
        TestServer(fixture, host=HOST) as local,
        TestClient(TestServer(create_app(tmp_path), host=HOST), headers=headers) as client,
    ):
        response = await client.post(
            "/run",
            json={"url": str(local.make_url("/check")), "count": 3, "seconds": 10, "consent": True},
        )
        assert response.status == 200
        first, second, done = _lines(await response.text())
        assert received == ["/check", "/check"]
        assert [first["status"], second["status"]] == [200, 503]
        assert second["live"]["status_codes"] == {"200": 1, "503": 1}
        saved = json.loads(next(tmp_path.glob("report_*.json")).read_text(encoding="utf-8"))
        assert done["report"] == saved
        stats = saved["stress"]
        assert saved["client_metrics"]["sent_headers"] == 2
        assert saved["client_metrics"]["completed"] == 2
        assert saved["client_metrics"]["failures"] == {}
        assert stats["total_requests"] == done["requests"] == len(received)
        assert stats["error_count"] == done["errors"] == 1
        assert stats["error_rate_pct"] == 50
        assert stats["actual_rps"] == pytest.approx(len(received) / stats["duration_sec"])


async def test_live_report_matches_concurrent_loopback_responses(tmp_path):
    """Exercise the portal relay and real engine with a bounded, private HTTP fixture."""
    active = peak = 0

    async def endpoint(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.15)
            return web.Response(text="ok")
        finally:
            active -= 1

    fixture = web.Application()
    fixture.router.add_get("/check", endpoint)
    config = AppConfig()
    config.stress.mode = "resource_aware"
    config.stress.aggressive = False
    config.stress.scenario = "uniform"
    config.stress.min_concurrent = config.stress.max_concurrent = 2
    config.stress.max_concurrent_cap = 2
    config.stress.max_rps = 10
    config.stress.warm_up_duration_sec = 0
    config.stress.progress_interval_sec = 0.25
    stream = AsyncMock()
    async with TestServer(fixture, host=HOST) as local:
        context = await relay_stress(
            StressEngine(config), local.make_url("/check"), 1, tmp_path, stream
        )
    assert peak == 2
    assert context.client_metrics["max_rps"] == 5
    assert context.client_metrics["sent_headers"] <= 5
    assert context.client_metrics["completed"] == context.stress_result.total_responses
    report = _saved_report(context, tmp_path)["stress"]
    assert report["total_responses"] >= 2
    assert report["status_code_distribution"]["200"] == report["total_responses"]
    assert report["actual_rps"] == pytest.approx(report["total_requests"] / report["duration_sec"])
    assert report["percentile_p95_ms"] > 0
    assert 0 < json.loads(stream.write.call_args.args[0])["requests"] <= report["total_requests"]


def _report_file(directory, name, payload):
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_index_reads_reports_without_changing_files(tmp_path):
    payload = {
        "base_url": "https://example.com/health",
        "test_start_utc": "2026-01-01T01:01:01+00:00",
        "test_end_utc": "2026-01-01T01:02:01+00:00",
        "stress": {
            "stress_mode": "local",
            "total_requests": 3,
            "error_count": 1,
            "actual_rps": 1.5,
            "avg_response_time_ms": 12.5,
            "percentile_p95_ms": 20,
            "apdex_score": 0.9,
            "stopped_reason": "duration",
        },
    }
    path = _report_file(tmp_path, "report_example.com_20260101_010101.json", payload)
    text = path.read_text(encoding="utf-8")
    before = path.stat().st_mtime_ns
    other = tmp_path / "notes.txt"
    other.write_text("keep", encoding="utf-8")
    broken = tmp_path / "report_example.com_20260101_010102.json"
    broken.write_text("{", encoding="utf-8")
    link = tmp_path / "report_example.com_20260101_010103.json"
    link.symlink_to(path)
    index = PortalIndex(tmp_path)
    index.sync()
    index.sync()
    assert path.read_text(encoding="utf-8") == text
    assert path.stat().st_mtime_ns == before
    assert broken.read_text(encoding="utf-8") == "{"
    assert other.read_text(encoding="utf-8") == "keep"
    listed = index.runs()
    assert [item["name"] for item in listed] == [path.stem]
    assert listed[0]["requests"] == 3
    assert listed[0]["errors"] == 1
    assert listed[0]["status"] == "done"
    assert index.document(path.stem) == text
    index.begin("https://example.com/health", "measure")
    index.observe({"live": {"requests": 2, "errors": 0, "rps": 1, "avg": 8, "p95": 9, "elapsed": 1}})
    running = index.runs()
    assert running[0]["status"] == "running"
    assert running[0]["requests"] == 2
    assert index.document(path.stem) == text
    assert path.stat().st_mtime_ns == before
    index.observe({"done": True, "requests": 99})
    assert index.runs()[0]["requests"] == 2
    index.end()
    assert [item["status"] for item in index.runs()] == ["done"]
    index.close()


def test_report_paths_ignore_links_and_other_names(tmp_path):
    html = tmp_path / "report_example.com_20260101_010101.html"
    data = tmp_path / "report_example.com_20260101_010101.json"
    html.write_text("<p>report</p>")
    data.write_text("{}")
    keep = tmp_path / "notes.txt"
    keep.write_text("keep")
    link = tmp_path / "report_example.com_20260101_010102.html"
    link.symlink_to(keep)
    assert {path.name for path in report_paths(tmp_path, html.name)} == {html.name, data.name}
    pdf = tmp_path / "report_example.com_20260101_010101.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    found = {path.name for path in report_paths(tmp_path, html.name)}
    assert found == {html.name, data.name, pdf.name}
    assert report_paths(tmp_path, link.name) == []
    for name in ("../notes.txt", "notes.txt", "report_example.com_20260101_010101.txt"):
        with pytest.raises(ValueError):
            report_paths(tmp_path, name)
    assert keep.read_text() == "keep"


async def test_portal_deletes_saved_reports(tmp_path):
    html = tmp_path / "report_example.com_20260101_010101.html"
    data = tmp_path / "report_example.com_20260101_010101.json"
    html.write_text("<p>report</p>")
    data.write_text("{}")
    keep = tmp_path / "notes.txt"
    keep.write_text("keep")
    app = create_app(tmp_path, AppConfig())
    headers = {"Origin": f"http://{HOST}:{PORT}"}
    async with TestClient(
        TestServer(app, host=HOST, port=0), headers={"Host": f"{HOST}:{PORT}"}
    ) as client:
        listed = await (await client.get("/reports")).json()
        assert html.name in listed["files"]
        assert data.name in listed["files"]
        rejected = await client.post(
            "/reports/delete", headers=headers, json={"name": "../notes.txt"}
        )
        assert rejected.status == 400
        removed = await client.post(
            "/reports/delete", headers=headers, json={"name": html.name}
        )
        assert removed.status == 200
        assert set((await removed.json())["deleted"]) == {html.name, data.name}
        assert not html.exists()
        assert not data.exists()
        assert keep.read_text() == "keep"
        again = await (await client.get("/reports")).json()
        assert again["files"] == []
        missing = await client.post(
            "/reports/delete", headers=headers, json={"name": html.name}
        )
        assert missing.status == 404


async def test_portal_lists_report_copy_without_rewriting_it(tmp_path):
    payload = {
        "base_url": "https://example.com/health",
        "test_start_utc": "2026-01-01T01:01:01+00:00",
        "stress": {"stress_mode": "local", "total_requests": 3, "error_count": 0},
    }
    path = _report_file(tmp_path, "report_example.com_20260101_010101.json", payload)
    html = tmp_path / "report_example.com_20260101_010101.html"
    html.write_text("<p>report</p>", encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    before = path.stat().st_mtime_ns
    app = create_app(tmp_path, AppConfig())
    headers = {"Host": f"{HOST}:{PORT}", "Origin": f"http://{HOST}:{PORT}"}
    async with TestClient(TestServer(app, host=HOST, port=0)) as client:
        page = await client.get("/", headers=headers)
        assert page.status == 200
        body = await page.text()
        assert f'v{VERSION}</small>' in body
        assert page.headers["Cache-Control"] == "no-store"
        assert 'id="clearLive"' in body and 'id="clearAnalysis"' in body
        for path_name in ("/style.css", "/app.js", "/logo.svg"):
            asset = await client.get(path_name, headers=headers)
            assert asset.status == 200
            await asset.read()
            assert asset.headers["Cache-Control"] == "no-cache"
            cached = await client.get(
                path_name, headers={**headers, "If-None-Match": asset.headers["ETag"]}
            )
            assert cached.status == 304
        assert 'id="nav-test"' in body
        assert 'id="nav-live"' in body
        assert 'id="nav-analysis"' in body
        assert 'id="nav-reports"' in body
        assert 'name="profile"' in body
        listed = await (await client.get("/api/runs", headers=headers)).json()
        assert listed["version"] == VERSION
        assert listed["runs"][0]["name"] == path.stem
        assert listed["runs"][0]["requests"] == 3
        assert "document" not in listed["runs"][0]
        opened = await client.get("/api/runs/" + path.stem, headers=headers)
        assert opened.status == 200
        assert await opened.text() == text
        assert (await client.get("/api/runs/notes", headers=headers)).status == 404
        assert path.read_text(encoding="utf-8") == text
        assert path.stat().st_mtime_ns == before
        pdf = await client.get("/reports/" + path.stem + ".pdf", headers=headers)
        assert pdf.status == 200
        assert pdf.content_type == "application/pdf"
        assert (await pdf.read()).startswith(b"%PDF")
        assert path.read_text(encoding="utf-8") == text
        assert path.stat().st_mtime_ns == before
        saved = tmp_path / f"{path.stem}.pdf"
        assert saved.is_file() and not saved.is_symlink()
        removed = await client.post(
            "/reports/delete", headers=headers, json={"name": path.name}
        )
        assert removed.status == 200
        again = await (await client.get("/api/runs", headers=headers)).json()
        assert again["runs"] == []
        assert not path.exists()
        assert not saved.exists()


async def test_portal_force_aggressive_and_stop(tmp_path, monkeypatch):
    monkeypatch.setattr("zirdeli.webgui.StressEngine", _Engine)
    _seen.update(configs=[], urls=[], wait=False, gate=None, started=None)
    base = AppConfig()
    app = create_app(tmp_path, base)
    headers = {"Origin": f"http://{HOST}:{PORT}"}
    async with TestClient(
        TestServer(app, host=HOST, port=0), headers={"Host": f"{HOST}:{PORT}"}
    ) as client:
        home = await client.get("/")
        assert home.status == 200
        assert 'id="force"' in await home.text()
        meta = await (await client.get("/reports")).json()
        assert meta["duration_sec"] == 60

        rejected = await client.post(
            "/run",
            headers=headers,
            json={"consent": True, "url": "http://127.0.0.1:9/", "force": "yes", "count": 1},
        )
        assert rejected.status == 400
        assert (await client.post("/stop", headers=headers, json={})).status == 409

        forced = await client.post(
            "/run",
            headers=headers,
            json={
                "consent": True,
                "url": "http://localhost:9000/health",
                "count": 5,
                "force": True,
                "aggressive": False,
            },
        )
        assert forced.status == 200
        body = _lines(await forced.text())
        assert body[0]["requests"] == 4
        assert body[-1]["done"] is True
        assert body[-1]["stopped"] == "duration"
        assert body[-1]["avg"] == 9
        assert body[-1]["report"]["stress"]["total_requests"] == 4
        assert body[-1]["report"]["base_url"] == "http://localhost:9000/health"
        assert _seen["configs"][0].stress.duration_sec == 60
        assert _seen["configs"][0].stress.until_failure_max_duration_sec == 60
        assert _seen["configs"][0].stress.scenario == "force"
        assert _seen["configs"][0].stress.aggressive is True
        assert _seen["configs"][0].stress.mode == "until_failure"
        assert _seen["urls"] == ["http://localhost:9000/health"]

        aggressive = await client.post(
            "/run",
            headers=headers,
            json={
                "consent": True,
                "url": "http://127.0.0.1:9000/health",
                "count": 5,
                "force": False,
                "aggressive": True,
            },
        )
        assert aggressive.status == 200
        assert _lines(await aggressive.text())[-1]["done"] is True
        assert _seen["configs"][1].stress.mode == "resource_aware"
        assert _seen["configs"][1].stress.scenario == "uniform"
        assert _seen["configs"][1].stress.aggressive is True
        assert _seen["configs"][1].stress.progress_interval_sec == 1
        assert base.stress.aggressive is False

        _seen["wait"] = True
        _seen["gate"] = asyncio.Event()
        _seen["started"] = asyncio.Event()
        running = asyncio.create_task(
            client.post(
                "/run",
                headers=headers,
                json={"consent": True, "url": "http://127.0.0.1:9000/", "force": True},
            )
        )
        await asyncio.wait_for(_seen["started"].wait(), 3)
        stopped = await client.post("/stop", headers=headers, json={})
        assert stopped.status == 200
        finished = await asyncio.wait_for(running, 3)
        assert _lines(await finished.text())[-1]["stopped"] == "user"
    assert list(tmp_path.glob("report_*.json"))


async def test_stop_sequential_run_during_blocked_read(tmp_path):
    started = asyncio.Event()
    release = asyncio.Event()

    async def hold(request):
        started.set()
        await release.wait()
        return web.Response(text="ok")

    fixture = web.Application()
    fixture.router.add_get("/hold", hold)
    headers = {"Host": f"{HOST}:{PORT}", "Origin": f"http://{HOST}:{PORT}"}
    async with (
        TestServer(fixture, host=HOST) as local,
        TestClient(TestServer(create_app(tmp_path), host=HOST), headers=headers) as client,
    ):
        try:
            data = {"url": str(local.make_url("/hold")), "count": 2, "seconds": 10, "consent": True}
            for invalid in [0, -1, 6, True, "1"]:
                assert (await client.post("/run", json={**data, "max_rps": invalid})).status == 400
            response = await client.post("/run", json=data)
            await asyncio.wait_for(started.wait(), 2)
            stale = await client.post("/stop", headers={"X-Run-Id": "expired"}, json={})
            assert stale.status == 409
            token = response.headers["X-Run-Id"]
            pulse = json.loads(await asyncio.wait_for(response.content.readline(), 3))
            assert pulse["telemetry"] is True
            assert pulse["client_metrics"]["sent_headers"] == 1
            assert pulse["client_metrics"]["completed"] == 0
            assert pulse["client_metrics"]["max_rps"] == 1
            stopped = await client.post("/stop", headers={"X-Run-Id": token}, json={})
            assert stopped.status == 200
            done = _lines(await asyncio.wait_for(response.text(), 2))[-1]
            assert done["stopped"] == done["report"]["stress"]["stopped_reason"] == "user"
            assert done["responses"] == 0 and done["requests"] == 1
            assert done["errors"] == 0
            assert done["report"]["client_metrics"]["failures"] == {}
            assert (await client.post("/stop", json={})).status == 409
        finally:
            release.set()


async def test_client_rates_packet_drops_and_counter_reset(monkeypatch):
    from types import SimpleNamespace

    from zirdeli import portal_monitor

    samples = iter([
        SimpleNamespace(bytes_sent=100, bytes_recv=50, dropin=7, dropout=4),
        SimpleNamespace(bytes_sent=500, bytes_recv=250, dropin=9, dropout=5),
        SimpleNamespace(bytes_sent=20, bytes_recv=400, dropin=1, dropout=5),
        None,
    ])
    clock = iter([10, 12, 13, 14])
    monkeypatch.setattr(portal_monitor, "_network", lambda: next(samples))
    monkeypatch.setattr(portal_monitor, "monotonic", lambda: next(clock))
    monitor = portal_monitor.PortalMonitor(60, 5)
    first = monitor.snapshot()
    assert first["bytes_sent_per_sec"] == 200
    assert first["bytes_recv_per_sec"] == 100
    assert first["dropin"] == 2
    assert first["dropout"] == 1
    reset = monitor.snapshot()
    assert reset["bytes_sent_per_sec"] is None
    assert reset["dropin"] is None
    assert reset["bytes_recv_per_sec"] == 150
    last = monitor.snapshot(final=True)
    assert last["peak_bytes_sent_per_sec"] == 200
    assert last["peak_bytes_recv_per_sec"] == 150
    assert last["dropout"] is None


async def test_portal_header_budget_rechecks_before_dispatch(monkeypatch):
    from zirdeli import portal_monitor

    now = [0.0]
    monkeypatch.setattr(portal_monitor, "monotonic", lambda: now[0])
    monitor = portal_monitor.PortalMonitor(60, 2)

    async def elapsed(delay):
        now[0] += delay

    monkeypatch.setattr(portal_monitor.asyncio, "sleep", elapsed)
    for _ in range(3):
        await monitor._before_headers(None, None, None)
    assert now[0] == 1
    monitor.stop()
    with pytest.raises(asyncio.CancelledError):
        await monitor._before_headers(None, None, None)
    assert monitor.sent_headers == 3


async def test_sequential_transport_failure_is_not_a_timeout(tmp_path):
    import errno
    import socket

    import aiohttp

    from zirdeli.utils.transport import failure_kind

    assert failure_kind(TimeoutError()) == "timeout"
    assert failure_kind(socket.gaierror()) == "dns"
    assert failure_kind(aiohttp.ServerDisconnectedError()) == "disconnected"
    assert failure_kind(ConnectionResetError()) == "connection_reset"
    stream = AsyncMock()
    with patch("zirdeli.webgui.ClientSession") as client:
        session = client.return_value.__aenter__.return_value = MagicMock()
        session.get.return_value.__aenter__.side_effect = aiohttp.ClientConnectorError(
            MagicMock(), ConnectionRefusedError(errno.ECONNREFUSED, "refused")
        )
        context = await measure(target_url("http://localhost:8080/"), 1, 2, tmp_path, stream)
    result = context.stress_result
    assert result.error_type_distribution == {"connection_refused": 1}
    assert result.request_timeline[0].timeouts == 0
    assert result.request_timeline[0].connection_resets == 0
    assert context.client_metrics["sent_headers"] == 0
    assert context.client_metrics["completed"] == 0
    report = _saved_report(context, tmp_path)
    assert report["client_metrics"]["failures"] == {"connection_refused": 1}
    html = next(tmp_path.glob("*.html")).read_text(encoding="utf-8")
    assert "Portal client" in html and "Host network" in html


async def test_browser_disconnect_stops_and_saves_sequential_run(tmp_path):
    started = asyncio.Event()
    release = asyncio.Event()

    async def hold(request):
        started.set()
        await release.wait()
        return web.Response(text="ok")

    fixture = web.Application()
    fixture.router.add_get("/hold", hold)
    headers = {"Host": f"{HOST}:{PORT}", "Origin": f"http://{HOST}:{PORT}"}
    async with (
        TestServer(fixture, host=HOST) as local,
        TestClient(TestServer(create_app(tmp_path), host=HOST), headers=headers) as client,
    ):
        try:
            response = await client.post("/run", json={
                "url": str(local.make_url("/hold")), "count": 2, "seconds": 10, "consent": True,
            })
            await asyncio.wait_for(started.wait(), 2)
            response.close()
            async with asyncio.timeout(3):
                while not list(tmp_path.glob("report_*.pdf")):
                    await asyncio.sleep(0.05)
            report = json.loads(next(tmp_path.glob("report_*.json")).read_text())
            assert report["stress"]["stopped_reason"] == "disconnected"
            assert report["client_metrics"]["sent_headers"] == 1
            assert report["stress"]["total_responses"] == 0
        finally:
            release.set()
