"""Data models for crawler results and page metrics."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field as PydanticField


class PageMetrics(BaseModel):
    """Per-URL metrics: requests, responses, bytes, status codes, timings."""

    url: str
    final_url: Optional[str] = None
    requests_sent: int = 0
    responses_received: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    status_code_distribution: Dict[int, int] = PydanticField(default_factory=dict)
    response_times_ms: List[float] = PydanticField(default_factory=list)

    @property
    def amplification_ratio(self) -> float:
        """bytes_received / bytes_sent; 0 if bytes_sent is 0."""
        if self.bytes_sent <= 0:
            return 0.0
        return self.bytes_received / self.bytes_sent

    @property
    def avg_response_time_ms(self) -> float:
        """Average response time in milliseconds."""
        if not self.response_times_ms:
            return 0.0
        return sum(self.response_times_ms) / len(self.response_times_ms)

    @property
    def max_response_time_ms(self) -> float:
        """Max response time in milliseconds."""
        return max(self.response_times_ms, default=0.0)

    @property
    def is_stable_200(self) -> bool:
        """True if majority of responses are 200 OK."""
        total = sum(self.status_code_distribution.values())
        if total == 0:
            return False
        return (self.status_code_distribution.get(200, 0) / total) >= 0.8


@dataclass
class CrawlResult:
    """Result of a full domain crawl: link map and URL metrics."""

    base_url: str
    discovered_urls: List[str] = field(default_factory=list)
    link_map: Dict[str, List[str]] = field(default_factory=dict)  # url -> outbound same-domain links
    metrics: Dict[str, PageMetrics] = field(default_factory=dict)  # url -> PageMetrics
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize for storage (JSON)."""
        return {
            "base_url": self.base_url,
            "discovered_urls": self.discovered_urls,
            "link_map": self.link_map,
            "metrics": {url: m.model_dump() for url, m in self.metrics.items()},
            "errors": self.errors,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CrawlResult":
        """Deserialize from storage."""
        metrics = {
            url: PageMetrics.model_validate(m)
            for url, m in data.get("metrics", {}).items()
        }
        return cls(
            base_url=data["base_url"],
            discovered_urls=data.get("discovered_urls", []),
            link_map=data.get("link_map", {}),
            metrics=metrics,
            errors=data.get("errors", []),
        )
