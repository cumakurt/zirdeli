"""Tests for stress engine (modes, empty URLs, kill switch)."""

import asyncio
import time

import pytest

from zirdeli.config import AppConfig
from zirdeli.scoring.models import RankedURL
from zirdeli.stress import StressEngine
from zirdeli.stress.models import StressResult


@pytest.mark.asyncio
async def test_stress_engine_empty_urls_returns_empty_result() -> None:
    """Run with empty URL list returns empty StressResult."""
    engine = StressEngine(config=AppConfig())
    result = await engine.run([])
    assert isinstance(result, StressResult)
    assert result.total_requests == 0
    assert result.duration_sec == 0


@pytest.mark.asyncio
async def test_stress_engine_trigger_kill_switch() -> None:
    """trigger_kill_switch sets internal flag (effective when kill_switch enabled)."""
    engine = StressEngine(config=AppConfig())
    assert engine._effective_kill_switch() is True  # default
    engine.trigger_kill_switch()
    assert engine._kill_switch is True


def test_stress_engine_effective_max_rps_aggressive() -> None:
    """Aggressive mode with max_traffic has no RPS cap; resource_aware keeps cap."""
    cfg = AppConfig()
    cfg.stress.aggressive = True
    cfg.stress.mode = "max_traffic"
    engine = StressEngine(config=cfg)
    assert engine._effective_max_rps() is None
    cfg.stress.mode = "resource_aware"
    engine2 = StressEngine(config=cfg)
    assert engine2._effective_max_rps() is not None  # resource_aware keeps RPS cap even when aggressive


def test_stress_engine_effective_kill_switch_disabled_when_aggressive() -> None:
    """When aggressive=True, kill switch is disabled."""
    cfg = AppConfig()
    cfg.stress.aggressive = True
    engine = StressEngine(config=cfg)
    assert engine._effective_kill_switch() is False


def _small_engine() -> StressEngine:
    cfg = AppConfig()
    cfg.stress.max_concurrent = 2
    cfg.stress.min_concurrent = 1
    cfg.stress.max_concurrent_cap = 2
    cfg.stress.aggressive = False
    cfg.stress.warm_up_duration_sec = 0
    cfg.stress.request_timeout_sec = 30
    cfg.stress.scenario_connection_hold_sec = 30
    cfg.stress.progress_interval_sec = 30
    cfg.stress.resource_check_interval_sec = 30
    return StressEngine(config=cfg)


@pytest.mark.asyncio
async def test_deadline_and_user_stop_cancel_inflight_requests() -> None:
    """A deadline or user stop ends the run without waiting out the request timeout."""

    async def hang(reader, writer):
        try:
            while True:
                chunk = await reader.read(1024)
                if not chunk:
                    break
        finally:
            writer.close()

    server = await asyncio.start_server(hang, "127.0.0.1", 0)
    sockets = server.sockets or []
    port = sockets[0].getsockname()[1]
    ranked = [
        RankedURL(
            url=f"http://127.0.0.1:{port}/hold",
            rank=1,
            score=0.0,
            amplification_ratio=0.0,
            bytes_received=0,
            stable_200=False,
        )
    ]
    try:
        fixed = _small_engine()
        started = time.perf_counter()
        result = await asyncio.wait_for(fixed.run(ranked, duration_sec=0.4), timeout=3)
        elapsed = time.perf_counter() - started
        assert elapsed < 2.5, elapsed
        assert result.stopped_reason == "duration"
        assert result.duration_sec < 2.5

        forced = _small_engine()
        forced.cfg.mode = "until_failure"
        forced.cfg.scenario = "force"

        async def stop_soon() -> None:
            await asyncio.sleep(0.3)
            forced.trigger_kill_switch()

        started = time.perf_counter()
        stopper = asyncio.create_task(stop_soon())
        result = await asyncio.wait_for(forced.run(ranked, duration_sec=30), timeout=3)
        await stopper
        elapsed = time.perf_counter() - started
        assert elapsed < 2.5, elapsed
        assert result.stopped_reason == "user"
        assert result.duration_sec < 2.5
    finally:
        server.close()
        await server.wait_closed()
