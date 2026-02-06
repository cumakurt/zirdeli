"""
Crawl data cache: persist crawl result and ranked URLs per domain.
Used to resume with existing data when the same site is run again.
If the cache directory is not writable (e.g. Docker volume permissions), saving is skipped and the run continues.
"""

import json
import re
from pathlib import Path
from typing import Optional, Tuple

import structlog

from zirdeli.crawler.models import CrawlResult
from zirdeli.scoring.models import RankedURL
from zirdeli.utils.url_utils import extract_domain

logger = structlog.get_logger(__name__)


def get_domain_key(url: str) -> str:
    """Return a filesystem-safe key for the domain (e.g. www_example_com)."""
    domain = extract_domain(url)
    key = re.sub(r"[^a-z0-9.-]", "_", domain.lower())
    key = re.sub(r"_+", "_", key).strip("_")
    return key or "default"


def get_cache_path(cache_dir: Path, domain_key: str) -> Path:
    """Path to the JSON file for this domain's crawl cache. Directory is created on save if needed."""
    return Path(cache_dir) / f"{domain_key}.json"


def save_crawl_data(
    cache_path: Path,
    crawl_result: CrawlResult,
    ranked_urls: list[RankedURL],
) -> bool:
    """Save crawl result and ranked URLs to a JSON file. Returns True if saved, False if skipped (e.g. permission denied)."""
    data = {
        "crawl": crawl_result.to_dict(),
        "ranked_urls": [u.model_dump() for u in ranked_urls],
    }
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    except (PermissionError, OSError) as e:
        logger.warning("cache_save_skipped", path=str(cache_path), reason=str(e))
        return False


def load_crawl_data(cache_path: Path) -> Optional[Tuple[CrawlResult, list[RankedURL]]]:
    """Load crawl result and ranked URLs from cache. Returns None if missing or invalid."""
    path = Path(cache_path)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        crawl_result = CrawlResult.from_dict(data["crawl"])
        ranked_urls = [RankedURL.model_validate(u) for u in data.get("ranked_urls", [])]
        return crawl_result, ranked_urls
    except Exception:
        return None
