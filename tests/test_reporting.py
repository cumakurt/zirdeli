"""Tests for report generation (stem, datetime formatting, ReportGenerator)."""

from pathlib import Path

from zirdeli.crawler.models import CrawlResult, PageMetrics
from zirdeli.reporting.models import ReportContext
from zirdeli.reporting.reporter import (
    ReportGenerator,
    _format_datetime_short,
    _report_stem,
)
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
    assert "pdf" in written
    assert written["html"].exists()
    assert written["json"].exists()
    assert written["pdf"].exists()
    assert written["pdf"].read_bytes().startswith(b"%PDF")
    assert written["html"].read_text(encoding="utf-8").find("example.com") >= 0
    import json as _json
    data = _json.loads(written["json"].read_text(encoding="utf-8"))
    assert data["base_url"] == "https://example.com"
    assert len(data.get("amplification_by_url", [])) >= 1


def test_breakdown_distinguishes_http_errors_and_no_response():
    from zirdeli.reporting.breakdown import build_breakdown, latency_distribution

    report = {
        "stress": {
            "total_requests": 10,
            "total_responses": 8,
            "status_code_distribution": {"200": 5, "302": 1, "404": 1, "503": 1},
            "request_timeline": [
                {"timestamp_sec": 1, "request_count": 4, "error_count": 1,
                 "total_response_time_ms": 240},
            ],
        },
        "resource_snapshots": [{"cpu_percent": 0}, {"cpu_percent": 20}, {"cpu_percent": 70}],
    }
    stats = build_breakdown(report)
    assert stats["http_2xx_pct"] == 50
    assert stats["response_rate_pct"] == 80
    assert stats["http_error_count"] == 2
    assert stats["without_response"] == 2
    assert stats["timeline_coverage_pct"] == 40
    assert stats["windows"][0]["avg_ms"] == 80
    assert stats["resources"]["cpu_percent"]["median"] == 20
    assert stats["resources"]["cpu_percent"]["mean"] == 30
    assert "ram_percent" not in stats["resources"]
    bins = latency_distribution([0, 99, 100, 249, 250, 500, 1000, 2000, 5000])
    assert [row["count"] for row in bins] == [2, 2, 1, 1, 1, 1, 1]
    assert not build_breakdown({})["windows"]


def test_detailed_reports_preserve_repeated_runs_and_time_range(tmp_path):
    import json

    from zirdeli.storage.portal_index import PortalIndex
    from zirdeli.stress.models import TimeBucket

    generator = ReportGenerator(tmp_path)
    targets = ["https://example.test/a", "https://example.test/b", "https://other.test/b"]
    stress = StressResult(
        total_requests=120, total_responses=120, duration_sec=120, response_times_ms=[100] * 120,
        status_code_distribution={200: 120},
        request_timeline=[
            TimeBucket(timestamp_sec=i, request_count=1, status_2xx=1, total_response_time_ms=100)
            for i in range(120)
        ],
    )
    reports = [
        generator.generate_all(ReportContext(
            CrawlResult(url), [], stress, url, tmp_path, test_start_utc="2026-02-05T12:00:00Z"
        ))
        for url in targets
    ]
    index = PortalIndex(tmp_path)
    try:
        index.sync()
        assert {row["target"] for row in index.runs()} == set(targets)
        for report, target in zip(reports, targets, strict=True):
            name = report["json"].stem
            assert report["html"].stem == report["pdf"].stem == name
            doc = json.loads(index.document(name))
            assert doc["report_id"] == name and doc["base_url"] == target
            windows = doc["breakdown"]["windows"]
            assert sum(row["request_count"] for row in windows) == 120
            assert windows[-1]["last_sec"] == 119
            assert len(windows) <= 36
            assert "Timeline CSV" in report["html"].read_text(encoding="utf-8")
            assert report["pdf"].read_bytes().startswith(b"%PDF")
    finally:
        index.close()


def test_report_embeds_brand_and_draws_each_chart_once(tmp_path, monkeypatch):
    from reportlab.graphics import renderPDF
    from reportlab.graphics.shapes import Group, String

    from zirdeli.stress.models import ResourceSnapshot, TimeBucket

    logos = []
    labels = []
    draw = renderPDF.draw

    def observe(drawing, canvas, *args, **kwargs):
        if isinstance(drawing.contents[0], Group):
            logos.append(canvas.getPageNumber())
        labels.extend(shape.text for shape in drawing.contents if isinstance(shape, String))
        return draw(drawing, canvas, *args, **kwargs)

    monkeypatch.setattr(renderPDF, "draw", observe)
    url = "https://example.test/"
    stress = StressResult(
        total_requests=4,
        total_responses=3,
        error_count=1,
        status_code_distribution={200: 2, 503: 1},
        error_type_distribution={"timeout": 1, "5xx": 1},
        request_timeline=[
            TimeBucket(timestamp_sec=0, request_count=3, error_count=1, status_2xx=2,
                       total_response_time_ms=51),
            TimeBucket(timestamp_sec=1, request_count=1, status_5xx=1, total_response_time_ms=8),
        ],
        resource_snapshots=[
            ResourceSnapshot(timestamp_sec=1, cpu_percent=17, ram_percent=61,
                             network_bytes_sent=900, network_bytes_recv=2300)
        ],
    )
    ranked = [RankedURL(url=url, rank=1, score=1, amplification_ratio=2.5,
                        bytes_received=250, stable_200=True)]
    paths = ReportGenerator(tmp_path).generate_all(
        ReportContext(CrawlResult(url), ranked, stress, url, tmp_path,
                      client_metrics={"failures": {"timeout": 1}})
    )
    html = paths["html"].read_text(encoding="utf-8")
    assert html.count('id="reportLogo"') == html.count("data:image/svg+xml;base64,") == 1
    assert html.count("<canvas ") == 6
    assert "chartNetwork" not in html and html.count('id="chartTrafficOverTime"') == 1
    assert html.count(">Client failures</h2>") == 1
    assert "Error Type Distribution" not in html
    assert len(logos) > 1 and logos == list(range(1, len(logos) + 1))
    for title in (
        "Requests and average latency",
        "Response breakdown",
        "Test host resources",
        "Host network counters (bytes)",
        "Traffic by phase (bytes)",
        "Amplification by URL",
    ):
        assert labels.count(title) == 1
    assert "Latency (ms)  max 26" in labels
    assert "CPU %  max 17" in labels
    assert "2.50x" in labels


def test_pdf_skips_aggregate_points_and_leaves_latency_gaps():
    from reportlab.graphics.shapes import Circle, PolyLine

    from zirdeli.reporting.pdf_charts import performance_charts

    fonts = ("Helvetica", "Helvetica-Bold")
    data = {
        "network_source": "aggregate",
        "network_timeline": [{"t": 1, "bytes_sent": 50, "bytes_recv": 120}],
        "stress": {
            "timeline_source": "aggregate",
            "request_timeline": [{"timestamp_sec": 0, "request_count": 1}],
        },
    }
    assert not list(performance_charts(data, 490, fonts))
    data["stress"] = {
        "timeline_source": "recorded",
        "request_timeline": [
            {"timestamp_sec": 0, "request_count": 1, "total_response_time_ms": 15},
            {"timestamp_sec": 1, "request_count": 1, "error_count": 1},
            {"timestamp_sec": 2, "request_count": 1, "total_response_time_ms": 21},
        ],
    }
    latency, _status = performance_charts(data, 490, fonts)
    # The request line is continuous. Two isolated latency points flank the missing reply.
    assert sum(isinstance(shape, PolyLine) for shape in latency.contents) == 1
    assert sum(isinstance(shape, Circle) for shape in latency.contents) == 5
