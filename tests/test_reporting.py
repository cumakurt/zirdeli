"""Tests for report generation (stem, datetime formatting, ReportGenerator)."""

from pathlib import Path

from zirdeli.reporting.reporter import (
    ReportGenerator,
    _format_datetime_short,
    _report_stem,
)
from zirdeli.reporting.models import ReportContext
from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.scoring.models import RankedURL
from zirdeli.stress.models import StressResult


def test_report_stem_with_utc() -> None:
    """Report stem includes domain key and timestamp from ISO UTC."""
    stem = _report_stem("https://www.example.com/", "2026-02-05T14:30:22.123Z")
    assert stem.startswith("report_")
    assert "www.example.com" in stem or "example" in stem
    assert "20260205" in stem
    assert "143022" in stem


def test_report_stem_no_utc_uses_now() -> None:
    """When test_start_utc is None, stem uses current time."""
    stem = _report_stem("https://example.com", None)
    assert stem.startswith("report_")
    assert "example" in stem
    # Format: report_<key>_YYYYMMDD_HHMMSS
    parts = stem.split("_")
    assert len(parts) >= 3
    assert len(parts[-1]) >= 6  # HHMMSS


def test_format_datetime_short() -> None:
    """ISO datetime is formatted for display in local system timezone."""
    out = _format_datetime_short("2026-02-05T14:30:22.123Z")
    assert "2026" in out
    assert "-" in out and ":" in out  # date and time
    # Output is local time (may include timezone abbrev or offset, not necessarily "UTC")


def test_format_datetime_short_none() -> None:
    """None or empty returns dash."""
    assert _format_datetime_short(None) == "—"
    assert _format_datetime_short("") == "—"


def test_report_generator_generate_all_minimal(tmp_path: Path) -> None:
    """Generate_all produces HTML and JSON with minimal context."""
    crawl = CrawlResult(base_url="https://example.com")
    crawl.discovered_urls = ["https://example.com/"]
    crawl.metrics["https://example.com/"] = PageMetrics(
        url="https://example.com/",
        bytes_sent=100,
        bytes_received=500,
        status_code_distribution={200: 1},
        response_times_ms=[50.0],
    )
    crawl.link_map["https://example.com/"] = []
    ranked = [
        RankedURL(
            url="https://example.com/",
            rank=1,
            score=1.0,
            amplification_ratio=5.0,
            bytes_received=500,
            stable_200=True,
        ),
    ]
    stress = StressResult(duration_sec=0, total_requests=0)
    ctx = ReportContext(
        crawl_result=crawl,
        ranked_urls=ranked,
        stress_result=stress,
        base_url="https://example.com",
        output_dir=tmp_path,
        test_start_utc="2026-02-05T12:00:00Z",
        test_end_utc="2026-02-05T12:01:00Z",
    )
    gen = ReportGenerator(output_dir=tmp_path)
    written = gen.generate_all(ctx)
    assert "html" in written
    assert "json" in written
    assert written["html"].exists()
    assert written["json"].exists()
    assert written["html"].read_text(encoding="utf-8").find("example.com") >= 0
    import json as _json
    data = _json.loads(written["json"].read_text(encoding="utf-8"))
    assert data["base_url"] == "https://example.com"
    assert len(data.get("amplification_by_url", [])) >= 1
