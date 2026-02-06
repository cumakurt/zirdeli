"""Shared pytest fixtures for zirdeli tests."""

from pathlib import Path
from typing import Generator

import pytest

from zirdeli.config import AppConfig
from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.scoring.models import RankedURL
from zirdeli.stress.models import StressResult


@pytest.fixture
def sample_crawl_result() -> CrawlResult:
    """Minimal CrawlResult with one URL and metrics."""
    result = CrawlResult(base_url="https://example.com")
    result.discovered_urls = ["https://example.com/", "https://example.com/foo"]
    result.metrics["https://example.com/"] = PageMetrics(
        url="https://example.com/",
        requests_sent=1,
        responses_received=1,
        bytes_sent=200,
        bytes_received=2000,
        status_code_distribution={200: 1},
        response_times_ms=[50.0, 60.0],
    )
    result.metrics["https://example.com/foo"] = PageMetrics(
        url="https://example.com/foo",
        requests_sent=1,
        responses_received=1,
        bytes_sent=180,
        bytes_received=900,
        status_code_distribution={200: 1},
        response_times_ms=[30.0],
    )
    result.link_map["https://example.com/"] = ["https://example.com/foo"]
    result.link_map["https://example.com/foo"] = []
    result.errors = []
    return result


@pytest.fixture
def sample_ranked_urls() -> list[RankedURL]:
    """Sample ranked URLs for stress/report tests."""
    return [
        RankedURL(
            url="https://example.com/",
            rank=1,
            score=0.95,
            amplification_ratio=10.0,
            bytes_received=2000,
            stable_200=True,
            dynamic_content_score=0.8,
        ),
        RankedURL(
            url="https://example.com/foo",
            rank=2,
            score=0.6,
            amplification_ratio=5.0,
            bytes_received=900,
            stable_200=True,
            dynamic_content_score=0.3,
        ),
    ]


@pytest.fixture
def app_config_default() -> AppConfig:
    """Default AppConfig (no file)."""
    return AppConfig()


@pytest.fixture
def app_config_from_yaml(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a temporary config.yaml and return its path."""
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "crawler:\n  max_depth: 3\n  max_urls_per_domain: 1000\nstress:\n  duration_sec: 30.0\n",
        encoding="utf-8",
    )
    yield config_path


@pytest.fixture
def empty_stress_result() -> StressResult:
    """Empty StressResult for report context."""
    return StressResult()
