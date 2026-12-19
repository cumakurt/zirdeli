"""
Report generation for HTML, JSON and PDF.
Domain link map, top 100 risky URLs, amplification charts, CPU/RAM/Network over time.
Report filenames include target domain and timestamp so each scan produces unique files.
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from zirdeli.constants import APP_NAME, DEVELOPER_INFO, VERSION
from zirdeli.reporting.branding import logo_uri
from zirdeli.reporting.breakdown import build_breakdown, detail_tables, latency_distribution
from zirdeli.reporting.models import ReportContext
from zirdeli.reporting.pdf_report import write_pdf
from zirdeli.storage import get_domain_key


def _report_stem(base_url: str, test_start_utc: str | None) -> str:
    """Return unique report basename: report_<domain_key>_<YYYYMMDD_HHMMSS>."""
    domain_key = get_domain_key(base_url or "unknown")
    if test_start_utc:
        # ISO "2026-02-05T14:30:22.123Z" -> "20260205_143022"
        clean = re.sub(r"[-:]", "", test_start_utc[:19].replace("T", "_"))
        if len(clean) >= 15:
            timestamp = clean  # YYYYMMDD_HHMMSS
        else:
            timestamp = clean.ljust(15, "0")
    else:
        now = datetime.now(UTC)
        timestamp = now.strftime("%Y%m%d_%H%M%S")
    return f"report_{domain_key}_{timestamp}"


def _format_datetime_short(iso_str: str | None) -> str:
    """Format ISO datetime for display in the system (local) timezone, not UTC."""
    if not iso_str:
        return "—"
    try:
        dt_utc = datetime.fromisoformat(iso_str)
        if dt_utc.tzinfo is None:
            dt_utc = dt_utc.replace(tzinfo=UTC)
        local = dt_utc.astimezone()
        # Show local time and timezone (e.g. "2026-02-06 14:27:32 UTC+3" or "EET")
        tz_str = local.strftime("%Z") if local.strftime("%Z") else local.strftime("%z")
        if tz_str and not tz_str.strip():
            tz_str = f"UTC{local.strftime('%z')}"
        return local.strftime("%Y-%m-%d %H:%M:%S") + (" " + tz_str if tz_str else "")
    except (ValueError, OverflowError, OSError):
        return iso_str[:19] if iso_str else "—"


def _build_status_summary(data: dict) -> list[dict[str, str]]:
    """Build status summary items for the report."""
    items = []
    items.append({"label": "Target", "value": data["base_url"], "desc": "Base URL under analysis."})
    items.append({
        "label": "Test start",
        "value": _format_datetime_short(data.get("test_start_utc")),
        "desc": "Date and time when the test run started (local system timezone).",
    })
    items.append({
        "label": "Test end",
        "value": _format_datetime_short(data.get("test_end_utc")),
        "desc": "Date and time when the test run finished (local system timezone).",
    })
    items.append({
        "label": "Crawl",
        "value": f"{data['discovered_urls_count']} URLs",
        "desc": "Same-domain URLs discovered during crawl; used for amplification and ranking.",
    })
    crawl_stats = data.get("crawl_stats", {})
    items.append({
        "label": "Crawl errors",
        "value": str(crawl_stats.get("errors_count", 0)),
        "desc": "URLs that failed during crawl (timeout, decode, etc.).",
    })
    items.append({
        "label": "Top URLs",
        "value": str(len(data["amplification_by_url"])),
        "desc": "URLs selected by amplification ratio, response size, and 200 OK stability.",
    })
    stress = data["stress"]
    items.append({
        "label": "Stress test",
        "value": f"{stress['total_requests']} requests, {stress['actual_rps']:.1f} RPS",
        "desc": "Observed request count and average requests per second.",
    })
    items.append({
        "label": "Response rate",
        "value": f"{stress.get('success_rate_pct', 0):.1f}%",
        "desc": "Percentage of stress requests that received a response.",
    })
    items.append({
        "label": "Error rate",
        "value": f"{stress.get('error_rate_pct', 0):.1f}%",
        "desc": "Percentage of stress requests that failed or timed out.",
    })
    items.append({
        "label": "Kill-switch",
        "value": "Triggered" if stress["kill_switch_triggered"] else "Not triggered",
        "desc": "Stops stress when RAM exceeds threshold to protect the host.",
    })
    items.append({
        "label": "Errors (count)",
        "value": str(stress["error_count"]),
        "desc": "Failed or timed-out requests during stress.",
    })
    if stress.get("stress_mode"):
        items.append({
            "label": "Stress mode",
            "value": stress["stress_mode"],
            "desc": "resource_aware | max_traffic | until_failure | ramp_up.",
        })
    if stress.get("stopped_reason"):
        items.append({
            "label": "Stopped reason",
            "value": stress["stopped_reason"],
            "desc": "Why stress run ended (duration, failure_threshold, etc.).",
        })
    return items


def _build_executive_detail(data: dict) -> list[str]:
    """Build detailed executive explanation paragraphs (resilience and L7 DoS perspective)."""
    stress = data["stress"]
    paras = []
    paras.append(
        "This report covers the recorded observations for this run. Host CPU, RAM and network "
        "samples refer to the machine running the test. They cannot establish server utilization."
    )
    paras.append(
        f"Estimated client traffic was {data['traffic_fmt']['total_sent']} "
        f"({data['traffic_fmt']['crawl_sent']} during crawl, {data['traffic_fmt']['stress_sent']} during stress). "
        f"The client received {data['traffic_fmt']['total_received']}. "
        f"The overall traffic ratio was {data.get('traffic_amplification_str', '—')} (received / sent)."
    )
    if stress["total_requests"] > 0:
        mode_str = f" ({stress.get('stress_mode', '')})" if stress.get("stress_mode") else ""
        reason_str = f" The recorded stop reason was {stress.get('stopped_reason', '')}." if stress.get("stopped_reason") else ""
        paras.append(
            f"The run recorded {stress['total_requests']} requests in {stress['duration_sec']:.1f} s at {stress['actual_rps']:.1f} RPS{mode_str}.{reason_str} "
            + ("Kill-switch triggered (high RAM). " if stress["kill_switch_triggered"] else "")
            + f"The response rate was {stress.get('success_rate_pct', 0):.2f}%. The engine recorded {stress.get('error_count', 0)} errors."
        )
        bp = data.get("breaking_point_summary") or {}
        if bp.get("summary_text"):
            paras.append("Breaking point: " + bp["summary_text"])
        def_sum = data.get("defense_summary") or {}
        if def_sum.get("total_defense_events", 0) > 0:
            paras.append(
                f"Defense response: {def_sum['total_defense_events']} events (429/503/403). "
                f"Retry-After used in {def_sum.get('retry_after_used_count', 0)} responses."
            )
    else:
        paras.append("Stress test was not run (skipped with --skip-stress or no URLs to test).")
    return paras


class ReportGenerator:
    """Generates HTML, JSON and PDF reports from ReportContext."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = Path(output_dir or "reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._env = Environment(
            loader=PackageLoader("zirdeli.reporting", "templates"),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def generate_all(self, ctx: ReportContext) -> dict[str, Path]:
        """Generate HTML, JSON and PDF reports. Returns paths to written files."""
        written: dict[str, Path] = {}
        data = ctx.to_dict()
        data["app_name"] = APP_NAME
        data["version"] = VERSION
        data["developer"] = DEVELOPER_INFO
        data["link_map"] = {k: v for k, v in list(ctx.crawl_result.link_map.items())[:500]}
        # Build amplification table with per-URL avg response time from crawl metrics
        data["amplification_by_url"] = []
        for u in ctx.ranked_urls:
            metrics = ctx.crawl_result.metrics.get(u.url)
            avg_ms = metrics.avg_response_time_ms if metrics else 0.0
            data["amplification_by_url"].append({
                "url": u.url,
                "rank": u.rank,
                "score": u.score,
                "amplification_ratio": u.amplification_ratio,
                "bytes_received": u.bytes_received,
                "stable_200": u.stable_200,
                "avg_response_time_ms": round(avg_ms, 2),
            })
        data["resource_timeline"] = [
            {"t": s["timestamp_sec"], "cpu": s["cpu_percent"], "ram": s["ram_percent"]}
            for s in data["resource_snapshots"]
        ]
        data["network_source"] = "host" if data["resource_snapshots"] else "aggregate"
        # Network timeline from resource_snapshots (bytes_sent/recv over time)
        if data["resource_snapshots"]:
            data["network_timeline"] = [
                {
                    "t": s["timestamp_sec"],
                    "bytes_sent": s.get("network_bytes_sent", 0),
                    "bytes_recv": s.get("network_bytes_recv", 0),
                }
                for s in data["resource_snapshots"]
            ]
        else:
            # Fallback: synthetic point from traffic totals so Time & Traffic chart has data
            traffic = data["traffic"]
            total_s = traffic.get("total_bytes_sent") or 0
            total_r = traffic.get("total_bytes_received") or 0
            if total_s > 0 or total_r > 0:
                data["network_timeline"] = [
                    {"t": 0.0, "bytes_sent": 0, "bytes_recv": 0},
                    {"t": 1.0, "bytes_sent": total_s, "bytes_recv": total_r},
                ]
            else:
                data["network_timeline"] = []
        # Traffic by phase for bar chart (Crawl sent/received, Stress sent/received)
        traffic = data["traffic"]
        data["traffic_chart"] = {
            "labels": ["Crawl sent", "Crawl received", "Stress sent", "Stress received"],
            "values": [
                traffic["crawl_bytes_sent"],
                traffic["crawl_bytes_received"],
                traffic["stress_bytes_sent"],
                traffic["stress_bytes_received"],
            ],
        }
        # Top N amplification for horizontal bar chart (first 15)
        amp_list = data.get("amplification_by_url", [])[:15]
        data["amplification_chart"] = {
            "labels": [u["url"][:50] + ("…" if len(u["url"]) > 50 else "") for u in amp_list],
            "ratios": [u["amplification_ratio"] for u in amp_list],
            "bytes_received": [u["bytes_received"] for u in amp_list],
        }

        def _fmt_bytes(n: int) -> str:
            if n >= 1_000_000_000:
                return f"{n / 1_000_000_000:.2f} GB"
            if n >= 1_000_000:
                return f"{n / 1_000_000:.2f} MB"
            if n >= 1_000:
                return f"{n / 1_000:.2f} KB"
            return f"{n} B"

        traffic = data["traffic"]
        total_sent = traffic["total_bytes_sent"]
        total_received = traffic["total_bytes_received"]
        traffic_amplification_ratio = (
            total_received / total_sent if total_sent and total_sent > 0 else 0.0
        )

        data["traffic_fmt"] = {
            "crawl_sent": _fmt_bytes(traffic["crawl_bytes_sent"]),
            "crawl_received": _fmt_bytes(traffic["crawl_bytes_received"]),
            "stress_sent": _fmt_bytes(traffic["stress_bytes_sent"]),
            "stress_received": _fmt_bytes(traffic["stress_bytes_received"]),
            "total_sent": _fmt_bytes(total_sent),
            "total_received": _fmt_bytes(total_received),
        }
        data["traffic_amplification_ratio"] = traffic_amplification_ratio
        data["traffic_amplification_str"] = (
            f"{traffic_amplification_ratio:.2f}×" if traffic_amplification_ratio else "—"
        )
        # Dashboard / executive summary metrics
        data["total_traffic_mb"] = round(
            (data["traffic"]["total_bytes_received"] + data["traffic"]["total_bytes_sent"]) / 1_000_000, 2
        )
        data["max_amplification"] = round(
            max((u["amplification_ratio"] for u in data.get("amplification_by_url", [])), default=0), 2
        )
        data["test_start_formatted"] = _format_datetime_short(data.get("test_start_utc"))
        data["test_end_formatted"] = _format_datetime_short(data.get("test_end_utc"))
        data["status_summary"] = _build_status_summary(data)

        # Resilience analysis (before executive_detail so summary can reference them)
        from zirdeli.reporting.analysis import (
            OWASP_RESILIENCE_MAPPING,
            generate_remediation,
            get_defense_summary,
        )
        from zirdeli.stress.models import BreakingPointSummary
        stress = ctx.stress_result
        defense_events = getattr(stress, "defense_events", []) or []
        breaking_point = getattr(stress, "breaking_point", None)
        data["defense_summary"] = get_defense_summary(defense_events)
        data["remediation"] = generate_remediation(stress, breaking_point or BreakingPointSummary(), defense_events)
        data["owasp_mapping"] = OWASP_RESILIENCE_MAPPING
        data["breaking_point_summary"] = breaking_point.model_dump() if breaking_point else None

        data["executive_detail"] = _build_executive_detail(data)

        # Ensure chart data exist when empty
        if "traffic_chart" not in data:
            data["traffic_chart"] = {"labels": [], "values": []}
        if "amplification_chart" not in data:
            data["amplification_chart"] = {"labels": [], "ratios": [], "bytes_received": []}
        if "network_timeline" not in data:
            data["network_timeline"] = []
        # Ensure stress has request_timeline for Time & Traffic charts (fallback when empty)
        stress_data = data.get("stress") or {}
        if not stress_data.get("request_timeline") and (stress_data.get("total_requests") or 0) > 0:
            total_req = stress_data.get("total_requests") or 0
            stress_data["timeline_source"] = "aggregate"
            status_dist = stress_data.get("status_code_distribution") or {}
            s2 = sum(v for k, v in status_dist.items() if 200 <= k < 300)
            s4 = sum(v for k, v in status_dist.items() if 400 <= k < 500)
            s5 = sum(v for k, v in status_dist.items() if 500 <= k < 600)
            data["stress"]["request_timeline"] = [
                {
                    "timestamp_sec": 0.0,
                    "request_count": total_req,
                    "error_count": stress_data.get("error_count") or 0,
                    "total_response_time_ms": 0.0,
                    "status_2xx": s2,
                    "status_4xx": s4,
                    "status_5xx": s5,
                    "status_429": status_dist.get(429, 0),
                    "status_503": status_dist.get(503, 0),
                    "status_403": status_dist.get(403, 0),
                    "timeouts": 0,
                    "connection_resets": 0,
                }
            ]

        stress_data.setdefault("timeline_source", "recorded" if stress_data["request_timeline"] else "none")
        data["breakdown"] = build_breakdown(data)
        data["breakdown"]["latency_distribution"] = latency_distribution(stress.response_times_ms)
        # resource_timeline: JS expects { t, cpu, ram } (alias for resource_snapshots)
        if "resource_timeline" not in data and data.get("resource_snapshots"):
            data["resource_timeline"] = [
                {"t": s["timestamp_sec"], "cpu": s["cpu_percent"], "ram": s["ram_percent"]}
                for s in data["resource_snapshots"]
            ]
        # Unique report filename: target domain + timestamp (no overwrite between scans)
        stem = _report_stem(ctx.base_url, ctx.test_start_utc)
        # Preserve the established timestamp suffix so older catalogs also recognize repeats.
        prefix, date, clock = stem.rsplit("_", 2)
        sequence = 1
        template = self._env.get_template("report.html")
        while True:
            html_path = self.output_dir / f"{stem}.html"
            json_path = html_path.with_suffix(".json")
            pdf_path = html_path.with_suffix(".pdf")
            if not any(p.exists() or p.is_symlink() for p in (json_path, pdf_path)):
                try:
                    output = html_path.open("x", encoding="utf-8")
                    break
                except FileExistsError:
                    pass
            sequence += 1
            stem = f"{prefix}_{sequence:04d}_{date}_{clock}"

        data["report_id"] = stem
        with output:
            output.write(template.render(
                **data, report_data=data, logo_uri=logo_uri(),
                detail_tables=list(detail_tables(data, data["breakdown"])),
            ))
        written["html"] = html_path

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        written["json"] = json_path

        write_pdf(pdf_path, data)
        written["pdf"] = pdf_path

        return written
