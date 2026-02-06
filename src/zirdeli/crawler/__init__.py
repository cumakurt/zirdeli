"""Domain-scoped crawler for link discovery and metrics collection."""

from zirdeli.crawler.crawler import DomainCrawler
from zirdeli.crawler.models import CrawlResult, PageMetrics

__all__ = ["DomainCrawler", "CrawlResult", "PageMetrics"]
