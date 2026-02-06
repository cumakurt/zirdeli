"""Utility modules for URL handling, headers, and logging."""

from zirdeli.utils.url_utils import canonicalize_url, same_domain, extract_domain
from zirdeli.utils.headers import random_headers

__all__ = ["canonicalize_url", "same_domain", "extract_domain", "random_headers"]
