"""Tests for amplification analyzer."""

from zirdeli.amplification import AmplificationAnalyzer
from zirdeli.amplification.models import URLAmplification
from zirdeli.crawler.models import CrawlResult, PageMetrics


def test_amplification_from_crawl_result() -> None:
    """from_crawl_result computes ratio and stable_200 from PageMetrics."""
    result = CrawlResult(base_url="https://example.com")
    result.metrics["https://example.com/"] = PageMetrics(
        url="https://example.com/",
        requests_sent=1,
        responses_received=1,
        bytes_sent=100,
        bytes_received=500,
        status_code_distribution={200: 1},
        response_times_ms=[50.0],
    )
    amps = AmplificationAnalyzer.from_crawl_result(result)
    assert len(amps) == 1
    assert amps[0].amplification_ratio == 5.0
    assert amps[0].bytes_received == 500
    assert amps[0].stable_200 is True


def test_amplification_from_crawl_result_empty() -> None:
    """Empty metrics yields empty list."""
    result = CrawlResult(base_url="https://example.com")
    amps = AmplificationAnalyzer.from_crawl_result(result)
    assert amps == []


def test_amplification_to_comparable_map() -> None:
    """to_comparable_map indexes by URL."""
    amps = [
        URLAmplification(
            url="https://example.com/a",
            bytes_sent=100,
            bytes_received=500,
            amplification_ratio=5.0,
            requests_sent=1,
            responses_received=1,
            stable_200=True,
        ),
    ]
    m = AmplificationAnalyzer.to_comparable_map(amps)
    assert "https://example.com/a" in m
    assert m["https://example.com/a"].amplification_ratio == 5.0
