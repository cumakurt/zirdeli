"""
L7 resilience scenario patterns: api_abuse, cache_bypass, burst_idle, spike, gradual_ramp,
connection_saturation, heavy_post. Custom headers/body and GraphQL POST body support.
Modifies URL and headers per request for realistic load patterns (authorized use only).
"""

import json
import random
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from zirdeli.config import StressConfig


# Valid scenario identifiers for URL/header variation
SCENARIO_URL_VARY = ("api_abuse", "cache_bypass", "heavy_post", "force")
SCENARIO_HEADER_VARY = ("cache_bypass", "heavy_post", "spike", "force")
ALL_SCENARIOS = (
    "uniform",
    "burst_idle",
    "api_abuse",
    "cache_bypass",
    "spike",
    "gradual_ramp",
    "connection_saturation",
    "heavy_post",
    "force",
)


def url_with_scenario(
    url: str,
    scenario: str,
    rnd: Optional[random.Random] = None,
) -> str:
    """
    Return URL with scenario-specific variation (api_abuse / cache_bypass add query entropy).
    uniform, burst_idle, spike, gradual_ramp, connection_saturation: return as-is.
    """
    rnd = rnd or random
    if scenario not in SCENARIO_URL_VARY:
        return url
    # force = cache_bypass-style URL variation (max pressure)
    use_scenario = "cache_bypass" if scenario == "force" else scenario
    parsed = urlparse(url)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    entropy_key = "_" + ("cb" if use_scenario == "cache_bypass" else "t")
    qs[entropy_key] = [str(rnd.randint(0, 2**31 - 1))]
    if use_scenario == "cache_bypass":
        qs["_"] = [str(rnd.random())]
    new_query = urlencode(
        [(k, v[0]) for k, v in sorted(qs.items())], doseq=False, safe=""
    )
    return urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        parsed.fragment,
    ))


def headers_for_scenario(
    base_headers: Dict[str, str],
    scenario: str,
    rnd: Optional[random.Random] = None,
    auth_header_value: Optional[str] = None,
) -> Dict[str, str]:
    """
    Return headers with scenario-specific variation and optional Authorization.
    cache_bypass: add Cache-Control, Pragma, X-Request-ID.
    spike: add X-Request-ID and Cache-Control for burst realism.
    heavy_post: add Content-Type when not set by body builder.
    """
    out = dict(base_headers)
    if auth_header_value:
        out["Authorization"] = auth_header_value
    rnd = rnd or random
    # force = cache_bypass-style headers (max pressure)
    use_scenario = "cache_bypass" if scenario == "force" else scenario
    if use_scenario == "cache_bypass" or scenario == "spike":
        out["Cache-Control"] = "no-cache, no-store, must-revalidate"
        out["Pragma"] = "no-cache"
        out["X-Request-ID"] = f"{rnd.randint(0, 2**31 - 1):x}-{rnd.randint(0, 2**16 - 1):x}"
    return out


def get_custom_headers(cfg: StressConfig) -> Dict[str, str]:
    """
    Parse custom_headers from config (JSON array of {name, value}).
    Returns dict to merge into request headers. Keys are normalized (e.g. content-type -> Content-Type).
    """
    raw = getattr(cfg, "custom_headers", None) or cfg.custom_headers
    if not raw or not raw.strip():
        return {}
    try:
        arr = json.loads(raw)
        if not isinstance(arr, list):
            return {}
        out: Dict[str, str] = {}
        for item in arr:
            if isinstance(item, dict):
                name = item.get("name") or item.get("Name")
                value = item.get("value") or item.get("Value")
                if name is not None and value is not None:
                    out[str(name).strip()] = str(value).strip()
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                out[str(item[0]).strip()] = str(item[1]).strip()
        return out
    except (json.JSONDecodeError, TypeError):
        return {}


def get_graphql_queries(cfg: StressConfig) -> List[str]:
    """Parse graphql_queries from config (JSON array of strings). Returns list of query strings."""
    raw = getattr(cfg, "graphql_queries", None) or cfg.graphql_queries
    if not raw or not raw.strip():
        return []
    try:
        arr = json.loads(raw)
        if not isinstance(arr, list):
            return []
        return [str(q).strip() for q in arr if q]
    except (json.JSONDecodeError, TypeError):
        return []


# Default GraphQL queries when graphql_stress_enabled but no graphql_queries provided
DEFAULT_GRAPHQL_QUERIES = [
    'query { __typename }',
    'query { __schema { queryType { name } } }',
    'query Introspection { __schema { types { name } } }',
]


def build_request_body(
    cfg: StressConfig,
    base_url: str,
    use_post: bool,
    scenario: str,
    rnd: Optional[random.Random] = None,
) -> Tuple[bytes, Optional[str]]:
    """
    Build request body for POST. Returns (body_bytes, content_type).
    When graphql_stress_enabled: use GraphQL JSON body with rotating query.
    Else when custom_post_body set: use it with custom_post_body_content_type.
    Else: empty bytes and None (caller uses data=b"").
    """
    rnd = rnd or random
    if not use_post:
        return b"", None

    # GraphQL: {"query": "query { __typename }"}
    if getattr(cfg, "graphql_stress_enabled", False):
        queries = get_graphql_queries(cfg) or DEFAULT_GRAPHQL_QUERIES
        if not queries:
            return b"", None
        query = rnd.choice(queries)
        payload = {"query": query}
        try:
            body = json.dumps(payload).encode("utf-8")
            return body, "application/json"
        except (TypeError, ValueError):
            return b"", None

    # Custom POST body
    raw = getattr(cfg, "custom_post_body", None) or cfg.custom_post_body
    if raw is not None and raw.strip():
        content_type = (
            getattr(cfg, "custom_post_body_content_type", None)
            or getattr(cfg, "custom_post_body_content_type", "application/json")
        )
        if not content_type:
            content_type = "application/json"
        try:
            return raw.encode("utf-8"), content_type
        except Exception:
            return raw.encode("utf-8", errors="replace"), content_type

    return b"", None


def effective_rps_spike(
    elapsed_sec: float,
    spike_duration_sec: float,
    base_rps: Optional[int],
    spike_multiplier: float,
) -> Optional[int]:
    """
    For scenario=spike: during first spike_duration_sec seconds return base_rps * spike_multiplier
    (capped by int); after that return base_rps. None means no cap.
    """
    if base_rps is None:
        return None
    if elapsed_sec < spike_duration_sec:
        return max(1, int(base_rps * spike_multiplier))
    return base_rps


def effective_rps_gradual_ramp(
    elapsed_sec: float,
    total_duration_sec: float,
    min_rps: int,
    max_rps: Optional[int],
) -> Optional[int]:
    """
    For scenario=gradual_ramp: linear increase from min_rps at t=0 to max_rps at t=total_duration_sec.
    If max_rps is None, use a high default for ramp (e.g. 10000).
    """
    if total_duration_sec <= 0:
        return max_rps if max_rps is not None else min_rps
    ratio = min(1.0, elapsed_sec / total_duration_sec)
    cap = max_rps if max_rps is not None else 10000
    return max(min_rps, int(min_rps + (cap - min_rps) * ratio))


def request_timeout_for_scenario(cfg: StressConfig, scenario: str) -> float:
    """
    Per-request timeout. When scenario=connection_saturation or force use
    scenario_connection_hold_sec to hold connections longer and stress connection limits.
    """
    if scenario in ("connection_saturation", "force"):
        return float(getattr(cfg, "scenario_connection_hold_sec", 30.0) or 30.0)
    return float(getattr(cfg, "request_timeout_sec", 30) or 30)
