"""Tests for discovery module (sitemap parsing, robots Sitemap extraction)."""

from zirdeli.crawler.discovery import (
    DEFAULT_SITEMAP_PATHS,
    extract_sitemap_urls_from_robots,
    parse_sitemap_xml,
)


def test_parse_sitemap_xml_urlset() -> None:
    """Parse a URL set sitemap returns page URLs."""
    xml = b"""<?xml version="1.0"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://example.com/</loc></url>
      <url><loc>https://example.com/page1</loc></url>
    </urlset>"""
    urls, sitemap_refs = parse_sitemap_xml(xml, "https://example.com")
    assert len(urls) == 2
    assert "https://example.com/" in urls or "https://example.com/page1" in urls
    assert len(sitemap_refs) == 0


def test_parse_sitemap_xml_sitemap_index() -> None:
    """Parse a sitemap index returns child sitemap refs."""
    xml = b"""<?xml version="1.0"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <sitemap><loc>https://example.com/sitemap1.xml</loc></sitemap>
      <sitemap><loc>https://example.com/sitemap2.xml</loc></sitemap>
    </sitemapindex>"""
    urls, sitemap_refs = parse_sitemap_xml(xml, "https://example.com")
    assert len(urls) == 0
    assert len(sitemap_refs) == 2
    assert "https://example.com/sitemap1.xml" in sitemap_refs
    assert "https://example.com/sitemap2.xml" in sitemap_refs


def test_parse_sitemap_xml_invalid_returns_empty() -> None:
    """Invalid XML returns empty lists."""
    urls, refs = parse_sitemap_xml(b"not xml at all", "https://example.com")
    assert urls == []
    assert refs == []


def test_extract_sitemap_urls_from_robots() -> None:
    """Sitemap lines from robots.txt are parsed to absolute URLs."""
    robots = """
User-agent: *
Disallow: /admin
Sitemap: https://example.com/sitemap.xml
Sitemap: /sitemap2.xml
"""
    urls = extract_sitemap_urls_from_robots(robots, "https://example.com")
    assert "https://example.com/sitemap.xml" in urls
    # Relative Sitemap is joined with base
    assert any("sitemap2" in u for u in urls)


def test_extract_sitemap_urls_from_robots_empty() -> None:
    """No Sitemap lines returns empty list."""
    urls = extract_sitemap_urls_from_robots("User-agent: *\nDisallow: /", "https://example.com")
    assert urls == []


def test_default_sitemap_paths_non_empty() -> None:
    """DEFAULT_SITEMAP_PATHS includes common locations."""
    assert "/sitemap.xml" in DEFAULT_SITEMAP_PATHS
    assert len(DEFAULT_SITEMAP_PATHS) >= 3
