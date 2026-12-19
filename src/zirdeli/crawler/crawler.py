"""
Domain-scoped crawler: same-domain only, canonicalization, param flood and loop protection.
Uses professional discovery: sitemaps (XML + robots.txt), common path probing, and enhanced
link extraction (forms, script/iframe, link rel, meta refresh).
"""

import asyncio
import re
import time
from collections import defaultdict
from typing import Callable, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import aiohttp
import structlog
from selectolax.lexbor import LexborHTMLParser

from zirdeli.config import AppConfig, CrawlerConfig
from zirdeli.crawler.discovery import (
    COMMON_DISCOVERY_PATHS,
    discover_via_sitemaps,
    extract_sitemap_urls_from_robots,
    probe_common_paths,
)
from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.utils.url_utils import canonicalize_url, same_domain, extract_domain, count_query_params
from zirdeli.utils.headers import random_headers

logger = structlog.get_logger(__name__)


class DomainCrawler:
    """
    Crawls a single domain only. Follows HTTP->HTTPS redirects.
    Applies URL canonicalization and param flood / infinite loop protection.
    """

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()
        self.cfg: CrawlerConfig = self.config.crawler
        self._seen: Set[str] = set()
        self._path_param_count: Dict[str, int] = defaultdict(int)  # path -> count of URLs with that path
        self._robots: Optional[RobotFileParser] = None
        self._robots_raw: Optional[str] = None  # for Sitemap: line extraction

    def _path_key(self, url: str) -> str:
        """Path part only (scheme + netloc + path, no query) for param flood check."""
        p = urlparse(url)
        # Return as string to be hashable and usable as dict key
        return f"{(p.scheme or 'https').lower()}://{(p.netloc or '').lower()}{p.path or '/'}"

    def _allowed_by_robots(self, url: str) -> bool:
        """Return True if robots.txt allows this URL (or robots not used)."""
        if not self.cfg.respect_robots_txt or self._robots is None:
            return True
        return self._robots.can_fetch("*", url)

    def _extract_links_enhanced(
        self,
        parser: LexborHTMLParser,
        page_url: str,
        base_url: str,
        base_domain: str,
    ) -> List[str]:
        """Extract same-domain links from HTML: a, link rel, meta refresh, form action, script/iframe src."""
        seen: Set[str] = set()
        links: List[str] = []

        def add(candidate: str) -> None:
            if not candidate or not candidate.strip():
                return
            full = urljoin(page_url, candidate.strip())
            if not same_domain(base_url, full, self.cfg.follow_http_to_https_redirect):
                return
            canon = canonicalize_url(full, base_url)
            if extract_domain(canon) == base_domain and canon not in seen:
                seen.add(canon)
                links.append(canon)

        # <a href="...">
        for node in parser.css("a"):
            href = node.attributes.get("href")
            if href:
                add(href)

        # <link rel="canonical" href="...">, <link rel="alternate" href="...">
        if self.cfg.extract_link_meta:
            for node in parser.css("link"):
                href = node.attributes.get("href")
                rel = (node.attributes.get("rel") or "").lower()
                if href and ("canonical" in rel or "alternate" in rel):
                    add(href)
            # <meta http-equiv="refresh" content="0;url=...">
            for node in parser.css("meta"):
                equiv = (node.attributes.get("http-equiv") or "").lower()
                if equiv != "refresh":
                    continue
                content = node.attributes.get("content") or ""
                m = re.search(r"url\s*=\s*([^\s;]+)", content, re.I)
                if m:
                    add(m.group(1).strip())

        # <form action="...">
        if self.cfg.extract_forms:
            for node in parser.css("form"):
                action = node.attributes.get("action")
                if action:
                    add(action)

        # <script src="...">, <iframe src="..."> (same-domain only)
        if self.cfg.extract_script_iframe:
            for tag in ("script", "iframe"):
                for node in parser.css(tag):
                    src = node.attributes.get("src")
                    if src:
                        add(src)

        return links

    async def _fetch_robots(self, session: aiohttp.ClientSession, base_url: str) -> None:
        """Fetch and parse robots.txt for base domain; keep raw text for Sitemap extraction."""
        parsed = urlparse(base_url)
        robots_url = f"{parsed.scheme or 'https'}://{parsed.netloc}/robots.txt"
        self._robots_raw = None
        try:
            async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    self._robots_raw = text
                    if self.cfg.respect_robots_txt:
                        self._robots = RobotFileParser()
                        self._robots.parse(text.splitlines())
                        logger.info("robots_txt_loaded", url=robots_url)
                else:
                    self._robots = None
        except Exception as e:
            logger.debug("robots_txt_fetch_failed", url=robots_url, error=str(e))
            self._robots = None

    async def crawl(
        self,
        start_url: str,
        progress_callback: Optional[Callable[[str, int, int, int], None]] = None,
    ) -> CrawlResult:
        """
        Crawl from start_url staying on same domain. Returns CrawlResult with
        discovered URLs, link map, and per-URL metrics. Uses concurrent workers.
        If progress_callback is set, calls it for each fetched URL with (url, status_code, bytes_sent, bytes_received).
        """
        result = CrawlResult(base_url=start_url)
        base_domain = extract_domain(start_url)
        start_canon = canonicalize_url(start_url)
        self._seen.clear()
        self._path_param_count.clear()
        concurrency = min(self.cfg.max_concurrent, self.cfg.max_urls_per_domain)
        lock = asyncio.Lock()

        connector = aiohttp.TCPConnector(
            limit=concurrency * 2,
            limit_per_host=concurrency,
            force_close=False,
        )
        timeout = aiohttp.ClientTimeout(total=self.cfg.request_timeout_sec)

        queue: asyncio.Queue[tuple[Optional[str], int]] = asyncio.Queue()

        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            await self._fetch_robots(session, start_url)

            parsed_base = urlparse(start_url)
            base_scheme_netloc = f"{parsed_base.scheme or 'https'}://{parsed_base.netloc}"

            # Add start URL to seen set FIRST to prevent duplicates from discovery
            self._seen.add(start_canon)

            # Professional discovery: sitemaps and common paths
            sitemap_urls_from_robots: List[str] = []
            if self.cfg.use_sitemap and self._robots_raw:
                sitemap_urls_from_robots = extract_sitemap_urls_from_robots(self._robots_raw, base_scheme_netloc)
            if self.cfg.use_sitemap:
                try:
                    discovered_sitemap = await discover_via_sitemaps(
                        session,
                        start_url,
                        sitemap_urls_from_robots,
                        try_default_paths=True,
                        max_sitemaps=self.cfg.max_sitemaps,
                    )
                    added_from_sitemap = 0
                    for u in discovered_sitemap:
                        if u not in self._seen and extract_domain(u) == base_domain:
                            if len(self._seen) < self.cfg.max_urls_per_domain:
                                self._seen.add(u)
                                await queue.put((u, 0))
                                added_from_sitemap += 1
                    if added_from_sitemap > 0:
                        logger.info("sitemap_discovery", count=added_from_sitemap, sample=discovered_sitemap[:3])
                except Exception as e:
                    logger.warning("sitemap_discovery_failed", error=str(e))
            if self.cfg.use_common_paths:
                try:
                    discovered_common = await probe_common_paths(
                        session,
                        start_url,
                        COMMON_DISCOVERY_PATHS,
                        timeout_sec=min(8.0, self.cfg.request_timeout_sec),
                        max_concurrent=self.cfg.common_paths_concurrent,
                    )
                    added_from_common = 0
                    for u in discovered_common:
                        if u not in self._seen and extract_domain(u) == base_domain:
                            if len(self._seen) < self.cfg.max_urls_per_domain:
                                self._seen.add(u)
                                await queue.put((u, 0))
                                added_from_common += 1
                    if added_from_common > 0:
                        logger.info("common_paths_discovery", count=added_from_common, sample=discovered_common[:5])
                except Exception as e:
                    logger.warning("common_paths_discovery_failed", error=str(e))

            # Queue start URL for crawling (already in seen set)
            await queue.put((start_canon, 0))

            async def worker() -> None:
                while True:
                    url, depth = await queue.get()
                    if url is None:
                        queue.task_done()
                        return
                    if len(result.discovered_urls) >= self.cfg.max_urls_per_domain:
                        queue.task_done()
                        continue
                    if depth > self.cfg.max_depth:
                        queue.task_done()
                        continue
                    if self.cfg.param_flood_protection:
                        path_key = self._path_key(url)
                        async with lock:
                            if self._path_param_count[path_key] >= self.cfg.max_query_params_per_path:
                                queue.task_done()
                                continue
                            self._path_param_count[path_key] += 1
                    if not self._allowed_by_robots(url):
                        queue.task_done()
                        continue

                    metrics, links = await self._fetch_and_parse(
                        session, url, result.base_url, base_domain, progress_callback
                    )
                    async with lock:
                        if metrics:
                            result.metrics[url] = metrics
                        else:
                            result.errors.append(url)
                        result.discovered_urls.append(url)
                        result.link_map[url] = links
                        for link in links:
                            if (
                                link not in self._seen
                                and len(result.discovered_urls) < self.cfg.max_urls_per_domain
                            ):
                                self._seen.add(link)
                                await queue.put((link, depth + 1))
                    queue.task_done()

            workers = [asyncio.create_task(worker()) for _ in range(concurrency)]
            await queue.join()
            for _ in range(concurrency):
                await queue.put((None, -1))
            await queue.join()
            for w in workers:
                w.cancel()
                try:
                    await w
                except asyncio.CancelledError:
                    pass

        return result

    async def _fetch_and_parse(
        self,
        session: aiohttp.ClientSession,
        url: str,
        base_url: str,
        base_domain: str,
        progress_callback: Optional[Callable[[str, int, int, int], None]] = None,
    ) -> tuple[Optional[PageMetrics], List[str]]:
        """Fetch URL, record metrics, parse HTML and return same-domain links."""
        metrics = PageMetrics(url=url)
        links: List[str] = []

        headers = random_headers()
        # Add Host header for compatibility with strict servers
        parsed_url = urlparse(url)
        headers["Host"] = parsed_url.netloc
        
        # Approximate bytes_sent: request line + headers (include full path with query)
        path_with_query = parsed_url.path or '/'
        if parsed_url.query:
            path_with_query += '?' + parsed_url.query
        req_line = f"GET {path_with_query} HTTP/1.1\r\n"
        req_headers = "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n"
        metrics.bytes_sent = len(req_line.encode()) + len(req_headers.encode())
        try:
            t0 = time.perf_counter()
            async with session.get(url, headers=headers, allow_redirects=self.cfg.follow_http_to_https_redirect, max_redirects=self.cfg.max_redirects) as resp:
                body = await resp.read()
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                metrics.final_url = str(resp.url)
                metrics.requests_sent = 1
                metrics.responses_received = 1
                metrics.bytes_received = len(body)
                metrics.status_code_distribution[resp.status] = metrics.status_code_distribution.get(resp.status, 0) + 1
                metrics.response_times_ms.append(elapsed_ms)

                if progress_callback:
                    progress_callback(url, resp.status, metrics.bytes_sent, metrics.bytes_received)

                # Handle content_type safely (may be None)
                content_type = resp.content_type or ''
                if "text/html" in content_type:
                    try:
                        parser = LexborHTMLParser(body)
                        links = self._extract_links_enhanced(parser, url, base_url, base_domain)
                    except Exception as e:
                        logger.debug("parse_links_failed", url=url, error=str(e))
        except asyncio.TimeoutError:
            logger.warning("fetch_timeout", url=url)
            if progress_callback:
                progress_callback(url, 0, metrics.bytes_sent, 0)  # 0 = timeout/error
            return None, []
        except aiohttp.ClientError as e:
            logger.warning("fetch_client_error", url=url, error=str(e))
            if progress_callback:
                progress_callback(url, 0, metrics.bytes_sent, 0)
            return None, []
        except Exception as e:
            logger.warning("fetch_error", url=url, error=str(e))
            if progress_callback:
                progress_callback(url, 0, metrics.bytes_sent, 0)
            return None, []

        return metrics, links
