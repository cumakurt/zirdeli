"""Tests for configuration loading and defaults."""

from pathlib import Path

import pytest

from zirdeli.config import AppConfig, CrawlerConfig, StressConfig


def test_app_config_defaults() -> None:
    """Default AppConfig has expected nested configs."""
    cfg = AppConfig()
    assert cfg.crawler.max_depth >= 1
    assert cfg.stress.duration_sec >= 5.0
    assert cfg.stress.mode in ("resource_aware", "max_traffic", "until_failure", "ramp_up")
    assert cfg.reporting.top_n_urls >= 10


def test_app_config_from_file_missing_uses_defaults() -> None:
    """When no config file exists, from_file returns default config."""
    cfg = AppConfig.from_file(Path("/nonexistent/config.yaml"))
    assert isinstance(cfg, AppConfig)
    assert isinstance(cfg.crawler, CrawlerConfig)
    assert isinstance(cfg.stress, StressConfig)


def test_app_config_from_yaml(app_config_from_yaml: Path) -> None:
    """Loading from YAML overrides defaults."""
    cfg = AppConfig.from_yaml(app_config_from_yaml)
    assert cfg.crawler.max_depth == 3
    assert cfg.crawler.max_urls_per_domain == 1000
    assert cfg.stress.duration_sec == 30.0


def test_app_config_from_file_resolves_yml() -> None:
    """from_file tries config.yaml then config.yml."""
    # When neither exists, returns default (no exception)
    cfg = AppConfig.from_file()
    assert cfg is not None


def test_crawler_config_bounds() -> None:
    """CrawlerConfig field bounds are enforced by Pydantic."""
    with pytest.raises(Exception):  # ValidationError
        CrawlerConfig(max_depth=0)
    with pytest.raises(Exception):
        CrawlerConfig(max_urls_per_domain=50)  # below ge=100
