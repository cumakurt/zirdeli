"""Tests for stress engine (modes, empty URLs, kill switch)."""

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
