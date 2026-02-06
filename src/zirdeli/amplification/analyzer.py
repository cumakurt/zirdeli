"""
Amplification analysis: amplification_ratio = bytes_received / bytes_sent per URL.
Produces comparable metrics for ranking.
"""

from typing import Dict, List

from zirdeli.amplification.models import URLAmplification
from zirdeli.crawler.models import CrawlResult, PageMetrics


class AmplificationAnalyzer:
    """Computes and compares amplification ratios from crawl metrics."""

    @staticmethod
    def from_crawl_result(result: CrawlResult) -> List[URLAmplification]:
        """
        Build URLAmplification list from CrawlResult.
        amplification_ratio = bytes_received / bytes_sent (0 if bytes_sent is 0).
        """
        out: List[URLAmplification] = []
        for url, m in result.metrics.items():
            ratio = m.amplification_ratio
            primary = 0
            if m.status_code_distribution:
                primary = max(m.status_code_distribution, key=m.status_code_distribution.get)  # type: ignore
            out.append(
                URLAmplification(
                    url=url,
                    bytes_sent=m.bytes_sent,
                    bytes_received=m.bytes_received,
                    amplification_ratio=ratio,
                    requests_sent=m.requests_sent,
                    responses_received=m.responses_received,
                    avg_response_time_ms=m.avg_response_time_ms,
                    max_response_time_ms=m.max_response_time_ms,
                    primary_status=primary,
                    stable_200=m.is_stable_200,
                )
            )
        return out

    @staticmethod
    def to_comparable_map(amplifications: List[URLAmplification]) -> Dict[str, URLAmplification]:
        """Index by URL for lookup."""
        return {a.url: a for a in amplifications}
