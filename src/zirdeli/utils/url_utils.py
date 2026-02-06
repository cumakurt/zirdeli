"""
URL canonicalization and domain checks.
Prevents infinite loops and param flood by normalizing URLs.
"""

import re
from urllib.parse import urljoin, urlparse, urlunparse, parse_qs, urlencode

from typing import Optional


def extract_domain(url: str) -> str:
    """Extract netloc (domain) from URL for same-domain checks."""
    parsed = urlparse(url)
    domain = (parsed.netloc or "").lower()
    # Strip optional port for comparison when checking same domain
    if ":" in domain:
        domain = domain.split(":")[0]
    return domain


def same_domain(base_url: str, candidate_url: str, allow_http_to_https: bool = True) -> bool:
    """
    Return True if candidate_url is on the same domain as base_url.
    If allow_http_to_https is True, http and https for same netloc are considered same domain.
    """
    base = urlparse(base_url)
    cand = urlparse(candidate_url)
    base_netloc = (base.netloc or "").lower()
    cand_netloc = (cand.netloc or "").lower()
    if base_netloc == cand_netloc:
        return True
    if not allow_http_to_https:
        return False
    # Normalize: strip default ports for comparison
    def norm(n: str) -> str:
        if n.endswith(":80") or n.endswith(":443"):
            return n.rsplit(":", 1)[0]
        return n
    return norm(base_netloc) == norm(cand_netloc)


def canonicalize_url(url: str, base: Optional[str] = None) -> str:
    """
    Normalize URL: resolve relative to base, remove fragment, sort query params,
    lowercase scheme/host, default path to /, remove duplicate slashes.
    Helps prevent infinite loops and param flood by treating equivalent URLs as one.
    """
    if base:
        url = urljoin(base, url)
    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    netloc = (parsed.netloc or "").lower()
    path = parsed.path or "/"
    # Normalize path: collapse repeated slashes (except leading)
    path = re.sub(r"/+", "/", path)
    if not path.startswith("/"):
        path = "/" + path
    query = parsed.query
    # Sort query params for canonical form (param flood protection)
    if query:
        params = parse_qs(query, keep_blank_values=True)
        # Sort by key; keep first value per key for deterministic order
        sorted_params = sorted(params.items())
        query = urlencode(
            [(k, v[0] if v else "") for k, v in sorted_params],
            doseq=False,
            safe="",
        )
    # No fragment in canonical URL
    return urlunparse((scheme, netloc, path, parsed.params, query, ""))


def count_query_params(url: str) -> int:
    """Return number of distinct query parameter names (for param flood protection)."""
    parsed = urlparse(url)
    if not parsed.query:
        return 0
    return len(parse_qs(parsed.query, keep_blank_values=True))
