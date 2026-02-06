"""Tests for crawl cache storage (domain key, path, save/load)."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.scoring.models import RankedURL
from zirdeli.storage.crawl_cache import (
    get_cache_path,
    get_domain_key,
    load_crawl_data,
    save_crawl_data,
)


def test_get_domain_key() -> None:
    """Domain key is filesystem-safe and consistent."""
    assert get_domain_key("https://www.example.com/path") == "www.example.com"
    assert get_domain_key("https://sub.domain.co.uk:443/") == "sub.domain.co.uk"
    # Special chars become underscore
    key = get_domain_key("https://foo-bar.baz.com/")
    assert " " not in key
    assert key == "foo-bar.baz.com"


def test_get_cache_path(tmp_path: Path) -> None:
    """Cache path is under cache_dir with domain key and .json."""
    p = get_cache_path(tmp_path, "www_example_com")
    assert p == tmp_path / "www_example_com.json"
    assert p.parent == tmp_path
    assert get_cache_path(tmp_path, "x") == tmp_path / "x.json"


def test_save_and_load_crawl_data(tmp_path: Path, sample_crawl_result: CrawlResult) -> None:
    """Save and load round-trip preserves crawl result and ranked URLs."""
    ranked = [
        RankedURL(
            url=sample_crawl_result.base_url,
            rank=1,
            score=1.0,
            amplification_ratio=10.0,
            bytes_received=1000,
            stable_200=True,
        ),
    ]
    cache_path = tmp_path / "test_domain.json"
    save_crawl_data(cache_path, sample_crawl_result, ranked)
    assert cache_path.exists()
    data = json.loads(cache_path.read_text(encoding="utf-8"))
    assert "crawl" in data
    assert "ranked_urls" in data
    assert len(data["ranked_urls"]) == 1

    loaded = load_crawl_data(cache_path)
    assert loaded is not None
    crawl_result, ranked_urls = loaded
    assert crawl_result.base_url == sample_crawl_result.base_url
    assert len(crawl_result.discovered_urls) == len(sample_crawl_result.discovered_urls)
    assert len(ranked_urls) == 1
    assert ranked_urls[0].url == sample_crawl_result.base_url


def test_load_crawl_data_missing_returns_none(tmp_path: Path) -> None:
    """Loading non-existent or invalid file returns None."""
    assert load_crawl_data(tmp_path / "nonexistent.json") is None
    invalid = tmp_path / "invalid.json"
    invalid.write_text("not valid json", encoding="utf-8")
    assert load_crawl_data(invalid) is None


def test_save_crawl_data_permission_error_returns_false(
    tmp_path: Path, sample_crawl_result: CrawlResult
) -> None:
    """When cache write fails with PermissionError, save_crawl_data returns False and does not raise."""
    ranked = [
        RankedURL(
            url=sample_crawl_result.base_url,
            rank=1,
            score=1.0,
            amplification_ratio=10.0,
            bytes_received=1000,
            stable_200=True,
        ),
    ]
    cache_path = tmp_path / "sub" / "cache.json"
    with patch("zirdeli.storage.crawl_cache.Path.write_text", side_effect=PermissionError(13, "Permission denied")):
        result = save_crawl_data(cache_path, sample_crawl_result, ranked)
    assert result is False
