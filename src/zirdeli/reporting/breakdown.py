"""Descriptive statistics shared by the portal and exported reports."""

from bisect import bisect_right
from math import ceil, isfinite
from statistics import fmean, median


def _number(value):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value):
        return value
    return None


def _percent(count, total):
    if count is None or not total:
        return None
    return round(100 * count / total, 4)


def _resources(snapshots):
    metrics = {}
    for key in ("cpu_percent", "ram_percent"):
        samples = [
            value
            for row in snapshots
            if isinstance(row, dict)
            if (value := _number(row.get(key))) is not None
        ]
        if samples:
            metrics[key] = {
                "samples": len(samples),
                "min": min(samples),
                "mean": round(fmean(samples), 2),
                "median": round(median(samples), 2),
                "max": max(samples),
                "last": samples[-1],
            }
    return metrics


def _windows(timeline):
    """Combine adjacent recorded seconds. Never interpolate unobserved seconds."""
    windows = []
    step = max(1, ceil(len(timeline) / 36))
    for i in range(0, len(timeline), step):
        rows = timeline[i : i + step]
        window = {
            "start_sec": rows[0]["timestamp_sec"],
            "last_sec": rows[-1]["timestamp_sec"],
            "samples": len(rows),
        }
        for key in (
            "request_count",
            "error_count",
            "status_2xx",
            "status_4xx",
            "status_5xx",
            "timeouts",
            "connection_resets",
        ):
            counts = [_number(row.get(key)) for row in rows]
            window[key] = sum(counts) if None not in counts else None
        # Only completed responses contribute a latency. HTTP errors have a response.
        failures = window["error_count"]
        responses = window["request_count"] - failures if failures is not None else 0
        times = [_number(row.get("total_response_time_ms")) for row in rows]
        window["avg_ms"] = (
            round(sum(times) / responses, 2) if responses > 0 and None not in times else None
        )
        windows.append(window)
    return windows


def recorded_timeline(stress):
    """Return valid observations, excluding synthetic points from older reports."""
    timeline = [
        row
        for row in stress.get("request_timeline") or []
        if isinstance(row, dict)
        and _number(row.get("request_count")) is not None
        and _number(row.get("timestamp_sec")) is not None
    ]
    # A single synthetic bucket was used by older reports without timing data.
    aggregate = stress.get("timeline_source") == "aggregate" or (
        "timeline_source" not in stress
        and len(timeline) == 1
        and timeline[0].get("total_response_time_ms") == 0
        and timeline[0]["request_count"] == stress.get("total_requests")
    )
    return [] if aggregate else timeline


def build_breakdown(data: dict) -> dict:
    """Also accepts older snapshots with missing fields when converting a JSON to PDF."""
    stress = data.get("stress") or {}
    requests = _number(stress.get("total_requests"))
    responses = _number(stress.get("total_responses"))
    duration = _number(stress.get("duration_sec"))
    codes = stress.get("status_code_distribution") or {}
    families = {f"{n}xx": 0 for n in range(1, 6)}
    for code, value in codes.items():
        if str(code).isdigit() and 100 <= int(code) <= 599 and _number(value) is not None:
            families[f"{int(code) // 100}xx"] += value
    classified = sum(families.values())
    http = [
        {
            "class": key,
            "count": value,
            "pct_requests": _percent(value, requests),
            "pct_responses": _percent(value, responses),
        }
        for key, value in families.items()
        if value
    ]
    unanswered = requests - responses if requests is not None and responses is not None else None
    traffic = data.get("traffic") or {}
    received = _number(traffic.get("stress_bytes_received"))
    sent = _number(traffic.get("stress_bytes_sent"))
    timeline = recorded_timeline(stress)
    covered = sum(row["request_count"] for row in timeline)
    p50 = _number(stress.get("percentile_p50_ms"))
    p95 = _number(stress.get("percentile_p95_ms"))
    p99 = _number(stress.get("percentile_p99_ms"))
    return {
        "http_classes": http,
        "classified_responses": classified,
        "unclassified_responses": responses - classified if responses is not None else None,
        "without_response": unanswered,
        "without_response_pct": _percent(unanswered, requests),
        "response_rate_pct": _percent(responses, requests),
        "http_2xx_pct": _percent(families["2xx"], requests) if classified else None,
        "http_error_count": families["4xx"] + families["5xx"] if classified else None,
        "p95_minus_p50_ms": round(p95 - p50, 2) if responses and p50 and p95 else None,
        "p99_over_p50": round(p99 / p50, 2) if responses and p50 and p99 else None,
        "sent_bytes_per_sec": round(sent / duration, 2) if duration and sent is not None else None,
        "received_bytes_per_sec": (
            round(received / duration, 2) if duration and received is not None else None
        ),
        "resources": _resources(data.get("resource_snapshots") or []),
        "recorded_buckets": len(timeline),
        "covered_requests": covered,
        "timeline_coverage_pct": _percent(covered, requests) if timeline else None,
        "windows": _windows(timeline),
    }


def latency_distribution(samples):
    """Count measured durations, without including missing responses or storing raw samples."""
    edges = (100, 250, 500, 1000, 2000, 5000)

    counts = [0] * (len(edges) + 1)
    for value in samples:
        if _number(value) is not None and value >= 0:
            counts[bisect_right(edges, value)] += 1
    total = sum(counts)
    if not total:
        return []
    return [
        {"min_ms": low, "max_exclusive_ms": high, "count": count, "pct": _percent(count, total)}
        for low, high, count in zip((0, *edges), (*edges, None), counts, strict=True)
    ]


def detail_tables(data, stats):
    """Shared captions and column order for print and HTML."""

    def fmt(value, suffix=""):
        if value is None:
            return "—"
        return f"{value:,.2f}{suffix}" if isinstance(value, float) else f"{value:,}{suffix}"

    def table(title, note, headers, rows, widths=None):
        return {
            "title": title,
            "note": note,
            "headers": headers,
            "rows": rows,
            "widths": widths or [1] * len(headers),
        }

    if data.get("stress", {}).get("total_requests"):
        yield table(
            "Request outcomes",
            "Response rate includes HTTP errors. Missing responses can include unfinished requests. "
            "Engine errors may overlap HTTP errors and must not be added to them.",
            ["HTTP 2xx / requests", "HTTP 4xx + 5xx", "Without response", "Unclassified replies"],
            [
                [
                    fmt(stats["http_2xx_pct"], "%"),
                    fmt(stats["http_error_count"]),
                    fmt(stats["without_response"]),
                    fmt(stats["unclassified_responses"]),
                ]
            ],
        )
    if stats["http_classes"]:
        yield table(
            "HTTP response families",
            "Shares use the denominators shown in the column headings.",
            ["Class", "Count", "Of requests", "Of responses"],
            [
                [
                    row["class"],
                    fmt(row["count"]),
                    fmt(row["pct_requests"], "%"),
                    fmt(row["pct_responses"], "%"),
                ]
                for row in stats["http_classes"]
            ],
        )
    latency = stats.get("latency_distribution", [])
    if latency:
        n = sum(row["count"] for row in latency)
        yield table(
            "Latency distribution",
            f"{n:,} recorded response times. Upper bounds are exclusive. "
            f"P95 minus P50 is {fmt(stats['p95_minus_p50_ms'], ' ms')}. "
            f"P99 / P50 is {fmt(stats['p99_over_p50'], '×')}.",
            ["From (ms)", "Below (ms)", "Samples", "Share"],
            [
                [
                    fmt(row["min_ms"]),
                    fmt(row["max_exclusive_ms"]),
                    fmt(row["count"]),
                    fmt(row["pct"], "%"),
                ]
                for row in latency
            ],
        )
    client = data.get("client_metrics")
    if client:
        yield table(
            "Portal client",
            "Dispatches count HTTP header writes, including redirects and retries. "
            "Completed responses require a fully read body. Process CPU may exceed 100% across cores.",
            [
                "Dispatches",
                "Complete replies",
                "Limit (RPS)",
                "Connections cap",
                "Peak CPU",
                "Peak RSS (B)",
            ],
            [
                [
                    fmt(client.get("sent_headers")),
                    fmt(client.get("completed")),
                    fmt(client.get("max_rps")),
                    fmt(client.get("max_connections")),
                    fmt(client.get("peak_cpu_percent"), "%"),
                    fmt(client.get("peak_rss_bytes")),
                ]
            ],
        )
        yield table(
            "Host network",
            "Rates and packet drops include all traffic on the test host. End-to-end packet loss "
            "cannot be inferred. A dash indicates unavailable counters or a very short run.",
            ["Peak upload (B/s)", "Peak download (B/s)", "Inbound drops", "Outbound drops"],
            [
                [
                    fmt(client.get("peak_bytes_sent_per_sec")),
                    fmt(client.get("peak_bytes_recv_per_sec")),
                    fmt(client.get("dropin")),
                    fmt(client.get("dropout")),
                ]
            ],
        )
    meanings = {
        "timeout": "The request exceeded its timeout",
        "connection_reset": "Connection reset during the request",
        "connection_refused": "Connection refused",
        "connection": "Connection failed",
        "dns": "Name resolution failed",
        "tls": "TLS connection failed",
        "payload": "Incomplete or invalid response body",
        "disconnected": "Server disconnected",
        "body_limit": "Response exceeded the client body limit",
        "other": "Unclassified client error",
    }
    errors = data.get("stress", {}).get("error_type_distribution") or {}
    # Portal and engine count the same failures. Use per-run counters when available.
    failures = {k: v for k, v in errors.items() if k not in ("4xx", "5xx") and v}
    failures.update((client or {}).get("failures") or {})
    if failures:
        yield table(
            "Client failures",
            "HTTP codes appear separately. Counts exclude requests cancelled on stop.",
            ["Category", "Technical meaning", "Count"],
            [
                [kind, meanings.get(kind, "Other engine error"), fmt(count)]
                for kind, count in sorted(failures.items())
            ],
            [2, 5, 1],
        )
    if stats["resources"]:
        yield table(
            "Test host resources",
            "Samples describe the client machine. The mean gives equal weight to each sample.",
            ["Metric", "Samples", "Min", "Mean", "Median", "Peak", "Last"],
            [
                [key.split("_")[0].upper() + " %"]
                + [fmt(row[k]) for k in ("samples", "min", "mean", "median", "max", "last")]
                for key, row in stats["resources"].items()
            ],
        )
    if stats["received_bytes_per_sec"] is not None or stats["sent_bytes_per_sec"] is not None:
        yield table(
            "Transfer rates",
            "Stress phase only. Sent bytes are estimated. Rates use the full run duration.",
            ["Estimated sent (B/s)", "Received (B/s)", "Mean response (B)"],
            [
                [
                    fmt(stats["sent_bytes_per_sec"]),
                    fmt(stats["received_bytes_per_sec"]),
                    fmt(data["stress"].get("avg_bytes_per_response")),
                ]
            ],
        )
    if stats["windows"]:
        yield table(
            "Recorded timeline",
            f"{stats['covered_requests']:,} requests in {stats['recorded_buckets']:,} recorded "
            f"buckets ({fmt(stats['timeline_coverage_pct'], '%')} of requests). "
            "Times identify the first and last bucket starts in each group. "
            "Latency is weighted by responses. Failures exclude HTTP status errors.",
            [
                "First s",
                "Last s",
                "Requests",
                "Failures",
                "Avg ms",
                "2xx",
                "4xx",
                "5xx",
                "Timeouts",
                "Resets",
            ],
            [
                [
                    fmt(row[k])
                    for k in (
                        "start_sec",
                        "last_sec",
                        "request_count",
                        "error_count",
                        "avg_ms",
                        "status_2xx",
                        "status_4xx",
                        "status_5xx",
                        "timeouts",
                        "connection_resets",
                    )
                ]
                for row in stats["windows"]
            ],
            [11, 11, 12, 10, 12, 8, 8, 8, 11, 9],
        )
