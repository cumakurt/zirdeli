"""Tests for URL ranking (URLRanker)."""

from __future__ import annotations

from zirdeli.amplification import AmplificationAnalyzer
from zirdeli.amplification.models import URLAmplification
from zirdeli.crawler.models import CrawlResult
from zirdeli.scoring.ranker import URLRanker
from zirdeli.scoring.models import RankedURL


def test_ranker_empty_returns_empty() -> None:
    """Ranking empty list returns empty list."""
    ranker = URLRanker(top_n=10)
    assert ranker.rank([]) == []


def test_ranker_single_url(sample_crawl_result: CrawlResult) -> None:
    """Single URL gets rank 1 and correct score components."""
    amps = AmplificationAnalyzer.from_crawl_result(sample_crawl_result)
    ranker = URLRanker(top_n=5)
    ranked = ranker.rank(amps)
    assert len(ranked) >= 1
    assert ranked[0].rank == 1
    assert ranked[0].score >= 0
    assert ranked[0].amplification_ratio >= 0
    assert ranked[0].url in [a.url for a in amps]


def test_ranker_top_n_limit() -> None:
    """Only top N URLs are returned."""
    amps = [
        URLAmplification(
            url=f"https://example.com/p{i}",
            bytes_sent=100,
            bytes_received=100 * (i + 1),
            amplification_ratio=float(i + 1),
            requests_sent=1,
            responses_received=1,
            stable_200=True,
        )
        for i in range(10)
    ]
    ranker = URLRanker(top_n=3)
    ranked = ranker.rank(amps)
    assert len(ranked) == 3
    # Highest amplification first
    assert ranked[0].amplification_ratio == 10.0
    assert ranked[1].amplification_ratio == 9.0
    assert ranked[2].amplification_ratio == 8.0


def test_ranker_weights_affect_order() -> None:
    """Different weights produce different ordering when ties exist."""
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
        URLAmplification(
            url="https://example.com/b",
            bytes_sent=100,
            bytes_received=500,
            amplification_ratio=5.0,
            requests_sent=1,
            responses_received=1,
            stable_200=False,
        ),
    ]
    ranker_stable = URLRanker(top_n=10, weight_stable_200=0.9)
    ranked = ranker_stable.rank(amps)
    assert len(ranked) == 2
    assert ranked[0].stable_200 is True
    assert ranked[0].url == "https://example.com/a"
