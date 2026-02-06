"""Crawl data storage: save/load per-domain crawl results and ranked URLs."""

from zirdeli.storage.crawl_cache import (
    get_domain_key,
    get_cache_path,
    save_crawl_data,
    load_crawl_data,
)

__all__ = ["get_domain_key", "get_cache_path", "save_crawl_data", "load_crawl_data"]
