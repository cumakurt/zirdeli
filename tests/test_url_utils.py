"""Tests for URL canonicalization and same-domain checks."""

import pytest

from zirdeli.utils.url_utils import canonicalize_url, same_domain, extract_domain, count_query_params


def test_extract_domain() -> None:
    assert extract_domain("https://www.example.com/path") == "www.example.com"
    assert extract_domain("http://example.com:80/") == "example.com"


def test_same_domain() -> None:
    assert same_domain("https://example.com", "https://example.com/foo") is True
    assert same_domain("https://example.com", "https://sub.example.com/") is False
    assert same_domain("http://example.com", "https://example.com/", allow_http_to_https=True) is True


def test_canonicalize_url() -> None:
    assert canonicalize_url("https://Example.COM/") == "https://example.com/"
    assert canonicalize_url("/foo", "https://example.com") == "https://example.com/foo"
    u = canonicalize_url("https://example.com/path?b=2&a=1")
    assert "a=1" in u and "b=2" in u


def test_count_query_params() -> None:
    assert count_query_params("https://example.com") == 0
    assert count_query_params("https://example.com?a=1&b=2") == 2


def test_canonicalize_url_fragment_removed() -> None:
    """Fragment is stripped in canonical URL."""
    u = canonicalize_url("https://example.com/path#section")
    assert "#" not in u
    assert u.rstrip("/") == "https://example.com/path"


def test_extract_domain_with_port() -> None:
    """Port is stripped from domain."""
    assert extract_domain("https://example.com:443/path") == "example.com"
    assert extract_domain("http://host:8080/") == "host"


def test_same_domain_subdomain_false() -> None:
    """Subdomain is not same domain by default (exact netloc match)."""
    assert same_domain("https://example.com", "https://www.example.com") is False
    assert same_domain("https://api.example.com", "https://example.com") is False
