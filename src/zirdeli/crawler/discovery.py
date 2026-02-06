"""
Professional crawl discovery: sitemaps (XML + robots.txt), common path probing.
Uses industry-standard techniques to discover pages beyond link following.
"""

import asyncio
import re
import xml.etree.ElementTree as ET
from typing import List, Set
from urllib.parse import urljoin, urlparse

import aiohttp
import structlog

from zirdeli.utils.url_utils import canonicalize_url, extract_domain

logger = structlog.get_logger(__name__)

# Common sitemap locations (try when robots.txt has none or fails)
DEFAULT_SITEMAP_PATHS = [
    "/sitemap.xml",
    "/sitemap_index.xml",
    "/sitemap-index.xml",
    "/sitemap_index.xml",
    "/sitemap1.xml",
    "/sitemap/sitemap.xml",
    "/sitemaps/sitemap.xml",
    "/post-sitemap.xml",
    "/page-sitemap.xml",
]

# Well-known paths for discovery (security / SEO style wordlist)
# Probing these reveals hidden endpoints, admin, API, backups.
COMMON_DISCOVERY_PATHS = [
    "/",
    "/index",
    "/index.html",
    "/home",
    "/admin",
    "/administrator",
    "/login",
    "/signin",
    "/logout",
    "/register",
    "/signup",
    "/api",
    "/api/v1",
    "/api/v2",
    "/graphql",
    "/rest",
    "/swagger",
    "/swagger-ui",
    "/swagger.json",
    "/openapi.json",
    "/docs",
    "/documentation",
    "/health",
    "/status",
    "/ready",
    "/live",
    "/metrics",
    "/actuator",
    "/actuator/health",
    "/wp-admin",
    "/wp-login.php",
    "/wp-content",
    "/.git",
    "/.env",
    "/backup",
    "/backups",
    "/tmp",
    "/temp",
    "/test",
    "/debug",
    "/config",
    "/configuration",
    "/settings",
    "/dashboard",
    "/panel",
    "/manager",
    "/console",
    "/user",
    "/users",
    "/account",
    "/profile",
    "/search",
    "/sitemap.xml",
    "/robots.txt",
    "/favicon.ico",
    "/crossdomain.xml",
    "/clientaccesspolicy.xml",
    "/.well-known/security.txt",
    "/.well-known/change-password",
    "/oauth",
    "/auth",
    "/token",
    "/.htaccess",
    "/phpinfo.php",
    "/info.php",
    "/server-status",
    "/server-info",
]


def _normalize_sitemap_ns(root: ET.Element) -> None:
    """Strip namespaces for easier tag matching (sitemaps use various ns)."""
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]


def parse_sitemap_xml(content: bytes, base_url: str) -> tuple[List[str], List[str]]:
    """
    Parse sitemap XML (urlset or sitemapindex). Returns (urls, child_sitemap_urls).
    Handles both http://www.sitemaps.org/schemas/sitemap/0.9 and plain tags.
    """
    urls: List[str] = []
    sitemap_refs: List[str] = []

    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        logger.debug("sitemap_parse_error", base_url=base_url, error=str(e))
        return urls, sitemap_refs

    _normalize_sitemap_ns(root)

    # Sitemap index: <sitemap><loc>...</loc></sitemap>
    for sitemap in root.findall(".//sitemap"):
        loc = sitemap.find("loc")
        if loc is not None and loc.text:
            sitemap_refs.append(loc.text.strip())
    # URL set: <url><loc>...</loc></url>
    for url_el in root.findall(".//url"):
        loc = url_el.find("loc")
        if loc is not None and loc.text:
            urls.append(loc.text.strip())

    return urls, sitemap_refs


async def fetch_sitemap_urls(
    session: aiohttp.ClientSession,
    sitemap_url: str,
    base_domain: str,
    seen_sitemaps: Set[str],
    max_sitemaps: int = 50,
) -> List[str]:
    """
    Recursively fetch sitemap(s) and return list of page URLs (same domain).
    Follows sitemap index references up to max_sitemaps.
    """
    if sitemap_url in seen_sitemaps or len(seen_sitemaps) >= max_sitemaps:
        return []
    seen_sitemaps.add(sitemap_url)
    all_urls: List[str] = []

    try:
        headers = {'Accept': 'application/xml, text/xml, */*'}
        async with session.get(sitemap_url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                return []
            
            # Handle gzip-compressed sitemaps (common for large sites)
            body = await resp.read()
            # Check for gzip magic bytes (ensure enough bytes to avoid index error)
            if len(body) >= 2 and body[:2] == b'\x1f\x8b':
                import gzip
                try:
                    body = gzip.decompress(body)
                except Exception:
                    pass
    except Exception as e:
        logger.debug("sitemap_fetch_failed", url=sitemap_url, error=str(e))
        return []

    urls, child_sitemaps = parse_sitemap_xml(body, sitemap_url)

    for u in urls:
        try:
            parsed = urlparse(u)
            if (parsed.netloc or "").lower() == base_domain.lower():
                all_urls.append(canonicalize_url(u))
        except Exception:
            pass

    for child_url in child_sitemaps:
        if len(seen_sitemaps) >= max_sitemaps:
            break
        child_domain = extract_domain(child_url)
        if child_domain.lower() != base_domain.lower():
            continue
        more = await fetch_sitemap_urls(
            session, child_url, base_domain, seen_sitemaps, max_sitemaps
        )
        all_urls.extend(more)

    return all_urls


def extract_sitemap_urls_from_robots(robots_content: str, base_scheme_netloc: str) -> List[str]:
    """Parse robots.txt for Sitemap: lines and return absolute URLs."""
    urls: List[str] = []
    for line in robots_content.splitlines():
        line = line.strip()
        if line.lower().startswith("sitemap:"):
            raw = line[8:].strip()
            if raw:
                urls.append(urljoin(base_scheme_netloc + "/", raw))
    return urls


async def discover_via_sitemaps(
    session: aiohttp.ClientSession,
    base_url: str,
    sitemap_urls_from_robots: List[str],
    try_default_paths: bool = True,
    max_sitemaps: int = 50,
) -> List[str]:
    """
    Discover URLs via sitemap(s). Uses sitemap_urls_from_robots first,
    then tries DEFAULT_SITEMAP_PATHS if try_default_paths.
    """
    base_domain = extract_domain(base_url)
    parsed = urlparse(base_url)
    base_scheme_netloc = f"{parsed.scheme or 'https'}://{parsed.netloc}"

    to_fetch: List[str] = list(sitemap_urls_from_robots)
    if try_default_paths:
        for path in DEFAULT_SITEMAP_PATHS:
            to_fetch.append(base_scheme_netloc.rstrip("/") + path)

    seen_sitemaps: Set[str] = set()
    seen_urls: Set[str] = set()
    all_urls: List[str] = []
    for sitemap_url in to_fetch:
        if len(seen_sitemaps) >= max_sitemaps:
            break
        urls = await fetch_sitemap_urls(
            session, sitemap_url, base_domain, seen_sitemaps, max_sitemaps
        )
        for u in urls:
            if u not in seen_urls:
                seen_urls.add(u)
                all_urls.append(u)
    return all_urls


async def _probe_one(
    session: aiohttp.ClientSession,
    url: str,
    timeout_sec: float,
) -> tuple[str, int | None]:
    """Probe one URL; return (url, status). Caller filters by accept_status."""
    try:
        async with session.head(url, timeout=aiohttp.ClientTimeout(total=timeout_sec)) as resp:
            return (url, resp.status)
    except Exception:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout_sec)) as resp:
                return (url, resp.status)
        except Exception:
            return (url, None)


async def probe_common_paths(
    session: aiohttp.ClientSession,
    base_url: str,
    paths: List[str],
    accept_status: tuple[int, ...] = (200, 201, 301, 302, 307, 308, 401, 403),
    timeout_sec: float = 8.0,
    max_concurrent: int = 30,
) -> List[str]:
    """
    Probe common paths with HEAD/GET; return URLs that return one of accept_status.
    Uses HEAD first, falls back to GET. Limits concurrency to avoid overwhelming target.
    """
    base_domain = extract_domain(base_url)
    parsed = urlparse(base_url)
    base_scheme_netloc = f"{parsed.scheme or 'https'}://{parsed.netloc}"
    url_list = [urljoin(base_scheme_netloc + "/", p.lstrip("/")) for p in paths]
    url_list = [u for u in url_list if extract_domain(u) == base_domain]
    discovered: List[str] = []

    sem = asyncio.Semaphore(max_concurrent)

    async def check(url: str) -> tuple[str, int | None]:
        async with sem:
            return await _probe_one(session, url, timeout_sec)

    results = await asyncio.gather(*[check(u) for u in url_list], return_exceptions=True)
    for r in results:
        if isinstance(r, Exception):
            continue
        url, status = r
        if status is not None and status in accept_status:
            discovered.append(canonicalize_url(url))
    return list(dict.fromkeys(discovered))
