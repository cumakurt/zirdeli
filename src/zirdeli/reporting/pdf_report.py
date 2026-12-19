"""PDF export of a saved report. The JSON document is the source; this writer does not change it."""

import json
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from zirdeli.constants import APP_NAME, DEVELOPER_INFO, VERSION
from zirdeli.reporting.branding import pdf_logo
from zirdeli.reporting.breakdown import build_breakdown, detail_tables
from zirdeli.reporting.pdf_charts import amplification_chart, performance_charts

_PAGE_W, _PAGE_H = A4
_MARGIN = 16 * mm
_INK = colors.HexColor("#19213a")
_MUTED = colors.HexColor("#54617b")
_HEADER = colors.HexColor("#1c2650")
_STRIPE = colors.HexColor("#f6f8fd")
_FONT = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_fonts_ready = False


def _use_fonts() -> tuple[str, str]:
    global _fonts_ready, _FONT, _FONT_BOLD
    if _fonts_ready:
        return _FONT, _FONT_BOLD
    regular = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    bold = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    if regular.is_file() and bold.is_file():
        pdfmetrics.registerFont(TTFont("ZirdeliSans", str(regular)))
        pdfmetrics.registerFont(TTFont("ZirdeliSans-Bold", str(bold)))
        _FONT = "ZirdeliSans"
        _FONT_BOLD = "ZirdeliSans-Bold"
    _fonts_ready = True
    return _FONT, _FONT_BOLD


def _plain(value) -> str:
    if value is None:
        return "-"
    text = str(value).replace("\u2014", "-").replace("\u2013", "-")
    text = text.replace("\u00d7", "x").replace("\u2192", "->").replace("\u2026", "...")
    if _FONT == "Helvetica":
        text = text.encode("latin-1", "replace").decode("latin-1")
    return text


def _esc(value) -> str:
    text = _plain(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _num(value, digits: int = 2) -> str:
    if isinstance(value, bool) or value is None:
        return "-"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return _plain(value)
    if digits == 0:
        return f"{int(number):,}"
    return f"{number:,.{digits}f}"


def _bytes(value) -> str:
    try:
        size = float(value or 0)
    except (TypeError, ValueError):
        return "-"
    units = ("B", "KB", "MB", "GB")
    unit = 0
    while size >= 1000 and unit < len(units) - 1:
        size /= 1000
        unit += 1
    if unit == 0:
        return f"{int(size)} B"
    return f"{size:.2f} {units[unit]}"


def _styles() -> dict[str, ParagraphStyle]:
    font, bold = _use_fonts()
    return {
        "title": ParagraphStyle(
            "PdfTitle", fontName=bold, fontSize=16, leading=20, textColor=_INK, spaceAfter=4
        ),
        "meta": ParagraphStyle(
            "PdfMeta", fontName=font, fontSize=9, leading=12, textColor=_MUTED, spaceAfter=8
        ),
        "h": ParagraphStyle(
            "PdfHead",
            fontName=bold,
            fontSize=12,
            leading=15,
            textColor=_INK,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "body": ParagraphStyle("PdfBody", fontName=font, fontSize=9, leading=12, textColor=_INK),
        "cell": ParagraphStyle("PdfCell", fontName=font, fontSize=8, leading=10, textColor=_INK),
        "head": ParagraphStyle(
            "PdfHeadCell", fontName=bold, fontSize=8, leading=10, textColor=colors.white
        ),
    }


def _table(headers: list[str], rows: list[list], widths: list[float], styles: dict):
    if not rows:
        return None
    head = [Paragraph(_esc(item), styles["head"]) for item in headers]
    body = [[Paragraph(_esc(item), styles["cell"]) for item in row] for row in rows]
    table = Table([head, *body], colWidths=widths, repeatRows=1, splitInRow=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _HEADER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _STRIPE]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d6dcea")),
            ]
        )
    )
    return table


def _pairs(items: list[tuple[str, str]], styles: dict, usable: float):
    rows = [[label, value] for label, value in items if value not in (None, "")]
    return _table(["Field", "Value"], rows, [usable * 0.38, usable * 0.62], styles)


def _add(story: list, flowable) -> None:
    if flowable is not None:
        story.append(flowable)


def _stress(data: dict) -> dict:
    stress = data.get("stress")
    return stress if isinstance(stress, dict) else {}


def _append_detail(story, section, stats, styles, usable):
    story.append(CondPageBreak(120))
    story.append(Paragraph(_esc(section["title"]), styles["h"]))
    caption = Paragraph(_esc(section["note"]), styles["meta"])
    caption.keepWithNext = len(section["rows"]) < 10
    story.append(caption)
    if section["title"] == "Latency distribution":
        samples = stats["latency_distribution"]
        strip = Drawing(usable, 12)
        x = 0
        for row, color in zip(
            samples,
            ("#11897a", "#31ab95", "#60bde0", "#5c7fdd", "#8270c8", "#ea994a", "#cc4b55"),
        ):
            width = usable * row["pct"] / 100
            if width:
                strip.add(Rect(x, 4, width, 8, fillColor=colors.HexColor(color), strokeColor=None))
            x += width
        story.append(strip)
    weights = section["widths"]
    _add(
        story,
        _table(
            section["headers"],
            section["rows"],
            [usable * w / sum(weights) for w in weights],
            styles,
        ),
    )


def _story(data: dict, styles: dict) -> list:
    stress = _stress(data)
    stats = data.get("breakdown") or build_breakdown(data)
    has_latency = bool(
        stats.get("latency_distribution")
        or stress.get("max_response_time_ms")
        or stress.get("avg_response_time_ms")
        or stress.get("percentile_p95_ms")
    )
    usable = _PAGE_W - 2 * _MARGIN - 12
    story: list = [
        Paragraph(f"{APP_NAME} stress test report", styles["title"]),
        Paragraph(
            f"Version {_esc(data.get('version') or VERSION)}. "
            f"Authorized capacity and resilience assessment. "
            f"{DEVELOPER_INFO.get('name', '')}",
            styles["meta"],
        ),
    ]
    identity = [
        ("Target", data.get("base_url") or "-"),
        ("Report ID", data.get("report_id")),
        ("Started", data.get("test_start_formatted") or data.get("test_start_utc") or "-"),
        ("Finished", data.get("test_end_formatted") or data.get("test_end_utc") or "-"),
        ("Mode", stress.get("stress_mode") or "-"),
        ("Scenario", stress.get("scenario_type") or "-"),
        ("Stop reason", stress.get("stopped_reason") or "-"),
        ("Kill-switch", "yes" if stress.get("kill_switch_triggered") else "no"),
    ]
    if stress.get("total_requests"):
        _add(
            story,
            _table(
                ["Requests", "Replies", "Engine errors", "Avg RPS", "Duration (s)"],
                [
                    [
                        _num(stress.get(key), digits)
                        for key, digits in (
                            ("total_requests", 0),
                            ("total_responses", 0),
                            ("error_count", 0),
                            ("actual_rps", 2),
                            ("duration_sec", 2),
                        )
                    ]
                ],
                [usable / 5] * 5,
                styles,
            ),
        )
    story.append(Paragraph("Run", styles["h"]))
    _add(story, _pairs(identity, styles, usable))

    if not stress.get("total_requests"):
        story.append(Paragraph("No stress requests were recorded for this run.", styles["body"]))
    story.append(Paragraph("Response quality", styles["h"]))
    _add(
        story,
        _pairs(
            [
                (
                    "Response rate",
                    f"{_num(stats['response_rate_pct'])}%"
                    if stats["response_rate_pct"] is not None
                    else "—",
                ),
                ("Error rate", f"{_num(stress.get('error_rate_pct'))}%"),
                ("Apdex", _num(stress.get("apdex_score"), 3) if has_latency else "—"),
                ("Apdex threshold (ms)", _num(stress.get("apdex_threshold_ms"))),
            ],
            styles,
            usable,
        ),
    )

    story.append(Paragraph("Performance", styles["h"]))
    if not has_latency:
        story.append(Paragraph("Response times were unavailable for this run.", styles["body"]))
    else:
        _add(
            story,
            _table(
                ["Min", "Average", "Max", "P50", "P95", "P99"],
                [
                    [
                        f"{_num(stress.get('min_response_time_ms'))} ms",
                        f"{_num(stress.get('avg_response_time_ms'))} ms",
                        f"{_num(stress.get('max_response_time_ms'))} ms",
                        f"{_num(stress.get('percentile_p50_ms'))} ms",
                        f"{_num(stress.get('percentile_p95_ms'))} ms",
                        f"{_num(stress.get('percentile_p99_ms'))} ms",
                    ]
                ],
                [usable / 6] * 6,
                styles,
            ),
        )

    remaining = []
    for section in detail_tables(data, stats):
        if section["title"] in ("Request outcomes", "HTTP response families"):
            _append_detail(story, section, stats, styles, usable)
        else:
            remaining.append(section)

    charts = list(performance_charts(data, usable, _use_fonts()))
    if charts:
        story.append(CondPageBreak(min(320, sum(chart.height for chart in charts) + 28)))
        story.append(Paragraph("Performance charts", styles["h"]))
        story.extend(charts)

    for section in remaining:
        _append_detail(story, section, stats, styles, usable)
    if stress.get("total_requests") and not stats["windows"]:
        story.append(
            Paragraph(
                "No measured time series is available. Only totals are shown.", styles["meta"]
            )
        )

    traffic = data.get("traffic") if isinstance(data.get("traffic"), dict) else {}
    if traffic:
        story.append(Paragraph("Traffic", styles["h"]))
        formatted = data.get("traffic_fmt") if isinstance(data.get("traffic_fmt"), dict) else {}
        _add(
            story,
            _pairs(
                [
                    (
                        "Crawl sent",
                        formatted.get("crawl_sent") or _bytes(traffic.get("crawl_bytes_sent")),
                    ),
                    (
                        "Crawl received",
                        formatted.get("crawl_received")
                        or _bytes(traffic.get("crawl_bytes_received")),
                    ),
                    (
                        "Stress sent (estimated)",
                        formatted.get("stress_sent") or _bytes(traffic.get("stress_bytes_sent")),
                    ),
                    (
                        "Stress received",
                        formatted.get("stress_received")
                        or _bytes(traffic.get("stress_bytes_received")),
                    ),
                    (
                        "Total sent (estimated)",
                        formatted.get("total_sent") or _bytes(traffic.get("total_bytes_sent")),
                    ),
                    (
                        "Total received",
                        formatted.get("total_received")
                        or _bytes(traffic.get("total_bytes_received")),
                    ),
                    ("Amplification", data.get("traffic_amplification_str") or "-"),
                ],
                styles,
                usable,
            ),
        )

    codes = stress.get("status_code_distribution") or {}
    if isinstance(codes, dict) and codes:
        story.append(Paragraph("Status codes", styles["h"]))
        code_rows = sorted(codes.items(), key=lambda item: str(item[0]))
        _add(
            story,
            _table(
                ["Code", "Count"],
                [[code, _num(count, 0)] for code, count in code_rows],
                [usable * 0.3, usable * 0.7],
                styles,
            ),
        )

    # Older exports may only contain HTTP family totals, without individual codes.
    errors = stress.get("error_type_distribution") or {}
    if not codes:
        families = [[k, _num(errors[k], 0)] for k in ("4xx", "5xx") if errors.get(k)]
        if families:
            story.append(Paragraph("HTTP errors", styles["h"]))
            _add(story, _table(["Class", "Count"], families, [usable / 2] * 2, styles))

    breaking = data.get("breaking_point_summary") or stress.get("breaking_point")
    if isinstance(breaking, dict) and any(breaking.values()):
        story.append(Paragraph("Breaking point", styles["h"]))
        if breaking.get("summary_text"):
            story.append(Paragraph(_esc(breaking.get("summary_text")), styles["body"]))
            story.append(Spacer(1, 4))
        _add(
            story,
            _pairs(
                [
                    ("Unstable after RPS", _num(breaking.get("unstable_after_rps"))),
                    ("Latency spike RPS", _num(breaking.get("first_latency_spike_rps"))),
                    ("Error burst RPS", _num(breaking.get("first_error_burst_rps"))),
                    ("Timeout RPS", _num(breaking.get("sustained_timeout_rps"))),
                ],
                styles,
                usable,
            ),
        )

    defense = data.get("defense_summary") if isinstance(data.get("defense_summary"), dict) else {}
    if defense.get("total_defense_events"):
        story.append(Paragraph("Defense response", styles["h"]))
        _add(
            story,
            _pairs(
                [
                    ("Events", _num(defense.get("total_defense_events"), 0)),
                    ("Retry-After", _num(defense.get("retry_after_used_count"), 0)),
                    ("First 429 (s)", _num(defense.get("first_429_at_sec"))),
                    ("First 503 (s)", _num(defense.get("first_503_at_sec"))),
                    ("First 403 (s)", _num(defense.get("first_403_at_sec"))),
                ],
                styles,
                usable,
            ),
        )

    slowest = stress.get("slowest_urls") or []
    if isinstance(slowest, list) and slowest:
        story.append(Paragraph("Slowest endpoints", styles["h"]))
        rows = []
        for index, item in enumerate(slowest[:10], start=1):
            if isinstance(item, dict):
                rows.append(
                    [index, item.get("url") or "", f"{_num(item.get('response_time_ms'))} ms"]
                )
        _add(
            story, _table(["#", "URL", "Time"], rows, [12 * mm, usable - 40 * mm, 28 * mm], styles)
        )

    failed = stress.get("failed_urls") or []
    if isinstance(failed, list) and failed:
        story.append(Paragraph("Failed endpoints", styles["h"]))
        rows = [[index, url] for index, url in enumerate(failed[:15], start=1)]
        _add(story, _table(["#", "URL"], rows, [12 * mm, usable - 12 * mm], styles))

    _add(story, amplification_chart(data, usable, _use_fonts()))
    ranked = data.get("amplification_by_url") or []
    if isinstance(ranked, list) and ranked:
        story.append(Paragraph("Amplification", styles["h"]))
        rows = []
        for item in ranked[:15]:
            if not isinstance(item, dict):
                continue
            rows.append(
                [
                    item.get("rank") or "",
                    item.get("url") or "",
                    _num(item.get("amplification_ratio")),
                    _bytes(item.get("bytes_received")),
                ]
            )
        _add(
            story,
            _table(
                ["#", "URL", "Ratio", "Received"],
                rows,
                [12 * mm, usable - 68 * mm, 24 * mm, 32 * mm],
                styles,
            ),
        )

    remediation = data.get("remediation") or []
    if isinstance(remediation, list) and remediation:
        story.append(Paragraph("Remediation", styles["h"]))
        rows = []
        for item in remediation:
            if not isinstance(item, dict):
                continue
            rows.append(
                [item.get("priority") or "", item.get("title") or "", item.get("description") or ""]
            )
        _add(
            story,
            _table(
                ["Priority", "Title", "Detail"], rows, [22 * mm, 42 * mm, usable - 64 * mm], styles
            ),
        )

    mapping = data.get("owasp_mapping") or []
    if isinstance(mapping, list) and mapping:
        story.append(Paragraph("OWASP and resilience", styles["h"]))
        rows = []
        for item in mapping:
            if not isinstance(item, dict):
                continue
            rows.append([item.get("id") or "", item.get("name") or "", item.get("relevance") or ""])
        _add(
            story,
            _table(["ID", "Name", "Relevance"], rows, [28 * mm, 48 * mm, usable - 76 * mm], styles),
        )

    notes = data.get("executive_detail") or []
    if isinstance(notes, list) and notes:
        story.append(Paragraph("Notes", styles["h"]))
        for note in notes:
            if note:
                story.append(Paragraph(_esc(note), styles["body"]))
                story.append(Spacer(1, 4))
    return story


def _footer(canvas, doc) -> None:
    font, bold = _use_fonts()
    canvas.saveState()
    renderPDF.draw(doc.logo, canvas, _MARGIN, _PAGE_H - 14 * mm)
    canvas.setFont(bold, 11)
    canvas.setFillColor(_INK)
    canvas.drawString(_MARGIN + doc.logo.width + 5, _PAGE_H - 9 * mm, APP_NAME)
    canvas.setFillColor(_MUTED)
    canvas.setFont(font, 8)
    canvas.drawRightString(_PAGE_W - _MARGIN, _PAGE_H - 9 * mm, "PERFORMANCE REPORT")
    canvas.setStrokeColor(colors.HexColor("#5359dc"))
    canvas.setLineWidth(1.5)
    canvas.line(_MARGIN, _PAGE_H - 15 * mm, _PAGE_W - _MARGIN, _PAGE_H - 15 * mm)
    canvas.drawString(_MARGIN, 8 * mm, "Authorized assessment   /   " + doc.report_id[:72])
    canvas.drawRightString(_PAGE_W - _MARGIN, 8 * mm, str(doc.page))
    canvas.restoreState()


def write_pdf(path: Path, data: dict) -> None:
    """Write one PDF. `path` is replaced only after the document is complete."""
    if not isinstance(data, dict):
        raise ValueError("A report must be a dictionary")  # noqa: TRY004 - legacy export API
    styles = _styles()
    partial = path.with_name(path.name + ".part")
    try:
        document = SimpleDocTemplate(
            str(partial),
            pagesize=A4,
            leftMargin=_MARGIN,
            rightMargin=_MARGIN,
            topMargin=19 * mm,
            bottomMargin=14 * mm,
            title=f"{APP_NAME} report",
            author=str(DEVELOPER_INFO.get("name") or APP_NAME),
        )
        document.report_id = _plain(data.get("report_id") or path.stem)
        document.logo = pdf_logo(33)
        document.build(_story(data, styles), onFirstPage=_footer, onLaterPages=_footer)
        partial.replace(path)
    finally:
        if partial.exists():
            partial.unlink()


def materialize_pdf(directory: Path, name: str) -> Path:
    """Build a missing PDF from the JSON report. The JSON file is only read."""
    if not name.endswith(".pdf"):
        raise ValueError
    root = directory.resolve()
    path = directory / name
    if path.is_symlink():
        raise ValueError
    if path.is_file():
        if not path.resolve().is_relative_to(root):
            raise ValueError
        return path
    source = path.with_suffix(".json")
    if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(root):
        raise ValueError
    data = json.loads(source.read_text(encoding="utf-8"))
    write_pdf(path, data)
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        path.unlink(missing_ok=True)
        raise ValueError
    return path
