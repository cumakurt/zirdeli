"""Tests for crawler data models (CrawlResult, PageMetrics)."""

from zirdeli.crawler.models import CrawlResult, PageMetrics


def test_page_metrics_defaults() -> None:
    """Default values for PageMetrics."""
    m = PageMetrics(url="https://example.com/")
    assert m.requests_sent == 0
    assert m.final_url is None


def test_page_metrics_amplification_ratio() -> None:
    """Amplification ratio is bytes_received / bytes_sent."""
    m = PageMetrics(
        url="https://example.com/",
        bytes_sent=100,
        bytes_received=500,
    )
    assert m.amplification_ratio == 5.0


def test_page_metrics_amplification_ratio_zero_sent() -> None:
    """Zero bytes_sent yields 0 ratio."""
    m = PageMetrics(url="https://example.com/", bytes_sent=0, bytes_received=100)
    assert m.amplification_ratio == 0.0


def test_page_metrics_stable_200() -> None:
    """is_stable_200 when majority of responses are 200."""
    m = PageMetrics(
        url="https://example.com/",
        status_code_distribution={200: 8, 404: 2},
    )
    assert m.is_stable_200 is True
    m2 = PageMetrics(
        url="https://example.com/",
        status_code_distribution={200: 5, 500: 5},
    )
    assert m2.is_stable_200 is False


def test_page_metrics_avg_response_time() -> None:
    """avg_response_time_ms and max_response_time_ms."""
    m = PageMetrics(
        url="https://example.com/",
        response_times_ms=[10.0, 20.0, 30.0],
    )
    assert m.avg_response_time_ms == 20.0
    assert m.max_response_time_ms == 30.0


def test_crawl_result_to_dict_roundtrip() -> None:
    """CrawlResult to_dict/from_dict round-trip."""
    result = CrawlResult(base_url="https://example.com")
    result.discovered_urls = ["https://example.com/"]
    result.metrics["https://example.com/"] = PageMetrics(
        url="https://example.com/",
        bytes_sent=100,
        bytes_received=500,
        status_code_distribution={200: 1},
        response_times_ms=[50.0],
    )
    result.link_map["https://example.com/"] = []
    result.errors = []
    data = result.to_dict()
    restored = CrawlResult.from_dict(data)
    assert restored.base_url == result.base_url
    assert restored.discovered_urls == result.discovered_urls
    assert list(restored.metrics.keys()) == list(result.metrics.keys())
    assert restored.metrics["https://example.com/"].bytes_received == 500
