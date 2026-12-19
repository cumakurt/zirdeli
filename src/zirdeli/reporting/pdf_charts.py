"""Print the HTML report's measured series as resolution-independent PDF graphics."""

from itertools import groupby
from math import ceil, floor, log10

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth

from zirdeli.reporting.breakdown import _number, recorded_timeline

_BLUE, _GREEN = HexColor("#2563c4"), HexColor("#118069")
_GOLD, _RED = HexColor("#ad7300"), HexColor("#cf384b")
_PURPLE, _ORANGE = HexColor("#7044d5"), HexColor("#c05318")
_INK, _MUTED, _GRID = map(HexColor, ("#19213a", "#54617b", "#dce2ef"))


def _compact(value):
    for scale, suffix in ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k")):
        if value >= scale:
            return f"{value / scale:.3g}{suffix}"
    return f"{value:g}"


def _scale(peak):
    # Four grid intervals, with integral ticks for request and response counts.
    step = max(1, peak / 4)
    unit = 10 ** floor(log10(step))
    return 4 * ceil(step / unit) * unit


def _draw_series(drawing, points, color):
    """Keep extrema in each printed column and break the line at missing samples."""
    for present, run in groupby(points, key=lambda p: p[1] is not None):
        if not present:
            continue
        path = []
        for _, column in groupby(run, key=lambda p: int(p[0])):
            values = list(column)
            if len(values) > 4:
                low = min(range(len(values)), key=lambda i: values[i][1])
                high = max(range(len(values)), key=lambda i: values[i][1])
                values = [values[i] for i in sorted({0, low, high, len(values) - 1})]
            path.extend(values)
        if len(path) > 1:
            drawing.add(PolyLine(path, strokeColor=color, strokeWidth=1.35, strokeLineJoin=1))
        if len(path) <= 16:
            for x, y in path:
                drawing.add(Circle(x, y, 1.9, fillColor=color, strokeColor=None))


class _Chart:
    def __init__(self, title, width, height, fonts):
        self.font, bold = fonts
        self.plot = Drawing(width, height)
        self.plot.add(Rect(0, 5, width, height - 8, rx=5, ry=5, fillColor=None, strokeColor=_GRID))
        self.plot.add(String(10, height - 20, title, fontName=bold, fontSize=9, fillColor=_INK))

    def label(self, x, y, text, color=_MUTED, anchor="start"):
        self.plot.add(
            String(x, y, text, fontName=self.font, fontSize=7.5, fillColor=color, textAnchor=anchor)
        )


def _lines(title, width, fonts, rows, series, *, dual=False, percent=False):
    chart = _Chart(title, width, 146, fonts)
    left, right = 43, width - (43 if dual else 23)
    bottom, height = 27, 84
    peaks = [max((v for v in values if v is not None), default=None) for _, _, values in series]
    maximum = max((v for v in peaks if v is not None), default=0)
    scales = [_scale(v or 0) if dual else 100 if percent else _scale(maximum) for v in peaks]
    for i in range(5):
        y = bottom + height * i / 4
        chart.plot.add(Line(left, y, right, y, strokeColor=_GRID, strokeWidth=0.5))
        chart.label(
            left - 6, y - 2.5, _compact(scales[0] * i / 4), _PURPLE if dual else _MUTED, "end"
        )
        if dual and peaks[1] is not None:
            chart.label(right + 6, y - 2.5, _compact(scales[1] * i / 4), _ORANGE)

    # Match the category axis of the HTML charts, including uneven sampling intervals.
    count = len(rows)
    xs = [left + (right - left) * (i / (count - 1) if count > 1 else 0.5) for i in range(count)]
    for i in sorted({round(j * (count - 1) / 6) for j in range(7)}):
        t = rows[i].get("t", rows[i].get("timestamp_sec"))
        if _number(t) is not None:
            chart.label(xs[i], 13, f"{t:.1f}s", anchor="middle")

    x = width - 10
    for i in reversed(range(len(series))):
        label, color, values = series[i]
        caption = label + ("  n/a" if peaks[i] is None else "  max " + _compact(peaks[i]))
        chart.label(x, 126, caption, color, "end")
        x -= stringWidth(caption, chart.font, 7.5) + 18
        points = (
            (xpos, bottom + height * v / scales[i] if v is not None else None)
            for xpos, v in zip(xs, values, strict=True)
        )
        _draw_series(chart.plot, points, color)
    return chart.plot


def _bars(data, width, fonts, *, ratios=False):
    labels = data.get("labels") or []
    values = data.get("ratios" if ratios else "values") or []
    rows = [(str(k), v) for k, v in zip(labels, values) if _number(v) is not None and v >= 0]
    if not rows:
        return None
    title = "Amplification by URL" if ratios else "Traffic by phase (bytes)"
    chart = _Chart(title, width, 40 + len(rows) * 16, fonts)
    start = 210 if ratios else 90
    span = width - start - 72
    maximum = max(v for _, v in rows) or 1
    for i, (label, value) in enumerate(rows):
        y = chart.plot.height - 38 - 16 * i
        while stringWidth(label, chart.font, 7.5) > start - 20:
            label = label[:-4] + "..."
        chart.label(10, y, label)
        if ratios:
            color = _RED if value >= 100 else _GOLD if value >= 50 else _BLUE
            text = f"{value:.2f}x"
        else:
            color = _GREEN if i % 2 else _BLUE
            text = f"{value:,.0f}" if value < 1e9 else _compact(value)
        chart.plot.add(Rect(start, y, span, 6, fillColor=_GRID, strokeColor=None))
        if value:
            chart.plot.add(
                Rect(start, y, span * value / maximum, 6, fillColor=color, strokeColor=None)
            )
        chart.label(width - 10, y, text, _INK, "end")
    return chart.plot


def performance_charts(data, width, fonts):
    """Use measured buckets only. Totals belong in the phase chart."""
    rows = recorded_timeline(data.get("stress") or {})
    if rows:
        counts = [row.get("request_count", 0) for row in rows]
        latency = []
        for row, count in zip(rows, counts, strict=True):
            replies = count - (_number(row.get("error_count")) or 0)
            total = _number(row.get("total_response_time_ms"))
            latency.append(
                floor(total / replies + 0.5) if replies > 0 and total is not None else None
            )
        yield _lines(
            "Requests and average latency",
            width,
            fonts,
            rows,
            [("Requests", _PURPLE, counts), ("Latency (ms)", _ORANGE, latency)],
            dual=True,
        )
        yield _lines(
            "Response breakdown",
            width,
            fonts,
            rows,
            [
                (family, color, [_number(row.get("status_" + family, 0)) for row in rows])
                for family, color in (("2xx", _GREEN), ("4xx", _GOLD), ("5xx", _RED))
            ],
        )

    resources = [
        row
        for row in data.get("resource_timeline") or data.get("resource_snapshots") or []
        if isinstance(row, dict)
    ]
    if resources:
        yield _lines(
            "Test host resources",
            width,
            fonts,
            resources,
            [
                (
                    "CPU %",
                    _BLUE,
                    [_number(row.get("cpu", row.get("cpu_percent"))) for row in resources],
                ),
                (
                    "RAM %",
                    _GREEN,
                    [_number(row.get("ram", row.get("ram_percent"))) for row in resources],
                ),
            ],
            percent=True,
        )

    network = [row for row in data.get("network_timeline") or [] if isinstance(row, dict)]
    if network and (
        data.get("network_source") == "host" or ("network_source" not in data and resources)
    ):
        yield _lines(
            "Host network counters (bytes)",
            width,
            fonts,
            network,
            [
                (
                    "Sent",
                    _BLUE,
                    [
                        _number(row.get("bytes_sent", row.get("network_bytes_sent")))
                        for row in network
                    ],
                ),
                (
                    "Received",
                    _GREEN,
                    [
                        _number(row.get("bytes_recv", row.get("network_bytes_recv")))
                        for row in network
                    ],
                ),
            ],
        )
    phase = _bars(data.get("traffic_chart") or {}, width, fonts)
    if phase:
        yield phase


def amplification_chart(data, width, fonts):
    return _bars(data.get("amplification_chart") or {}, width, fonts, ratios=True)
