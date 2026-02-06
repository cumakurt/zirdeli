"""Tests for stress scenarios: custom headers/body, GraphQL, spike, gradual_ramp, connection_saturation."""

import json
import pytest

from zirdeli.config import AppConfig, StressConfig
from zirdeli.stress.scenarios import (
    ALL_SCENARIOS,
    build_request_body,
    effective_rps_gradual_ramp,
    effective_rps_spike,
    get_custom_headers,
    get_graphql_queries,
    headers_for_scenario,
    request_timeout_for_scenario,
    url_with_scenario,
)


def test_url_with_scenario_uniform_unchanged() -> None:
    """uniform and burst_idle return URL as-is."""
    url = "https://example.com/path"
    assert url_with_scenario(url, "uniform") == url
    assert url_with_scenario(url, "burst_idle") == url
    assert url_with_scenario(url, "spike") == url
    assert url_with_scenario(url, "gradual_ramp") == url
    assert url_with_scenario(url, "connection_saturation") == url


def test_url_with_scenario_api_abuse_adds_query() -> None:
    """api_abuse adds entropy query param."""
    url = "https://example.com/path"
    out = url_with_scenario(url, "api_abuse")
    assert out != url
    assert "_t=" in out or "&_t=" in out


def test_url_with_scenario_cache_bypass_adds_query() -> None:
    """cache_bypass adds entropy params."""
    url = "https://example.com/path"
    out = url_with_scenario(url, "cache_bypass")
    assert "_cb=" in out or "&_cb=" in out


def test_headers_for_scenario_auth() -> None:
    """auth_header_value is set when provided."""
    base = {"User-Agent": "test"}
    out = headers_for_scenario(base, "uniform", auth_header_value="Bearer x")
    assert out["Authorization"] == "Bearer x"


def test_headers_for_scenario_cache_bypass_adds_headers() -> None:
    """cache_bypass adds Cache-Control, Pragma, X-Request-ID."""
    base = {"User-Agent": "test"}
    out = headers_for_scenario(base, "cache_bypass")
    assert "Cache-Control" in out
    assert "X-Request-ID" in out


def test_get_custom_headers_empty() -> None:
    """Empty or missing custom_headers returns {}."""
    cfg = StressConfig()
    assert get_custom_headers(cfg) == {}
    cfg.custom_headers = ""
    assert get_custom_headers(cfg) == {}


def test_get_custom_headers_json_array() -> None:
    """Parse JSON array of {name, value}."""
    cfg = StressConfig(custom_headers='[{"name":"X-Foo","value":"bar"}]')
    out = get_custom_headers(cfg)
    assert out == {"X-Foo": "bar"}


def test_get_graphql_queries_empty() -> None:
    """Empty or missing graphql_queries returns []."""
    cfg = StressConfig()
    assert get_graphql_queries(cfg) == []


def test_get_graphql_queries_json_array() -> None:
    """Parse JSON array of query strings."""
    cfg = StressConfig(graphql_queries='["query { __typename }","query { x }"]')
    out = get_graphql_queries(cfg)
    assert len(out) == 2
    assert "__typename" in out[0]


def test_build_request_body_get_returns_empty() -> None:
    """GET request returns empty body and None content_type."""
    cfg = StressConfig()
    body, ct = build_request_body(cfg, "https://example.com", False, "uniform")
    assert body == b""
    assert ct is None


def test_build_request_body_post_no_custom_returns_empty() -> None:
    """POST with no custom_post_body and no GraphQL returns empty."""
    cfg = StressConfig(allow_post=True)
    body, ct = build_request_body(cfg, "https://example.com", True, "uniform")
    assert body == b""
    assert ct is None


def test_build_request_body_custom_post() -> None:
    """POST with custom_post_body returns encoded body and content_type."""
    cfg = StressConfig(
        custom_post_body='{"key":"value"}',
        custom_post_body_content_type="application/json",
    )
    body, ct = build_request_body(cfg, "https://example.com", True, "uniform")
    assert body == b'{"key":"value"}'
    assert ct == "application/json"


def test_build_request_body_graphql() -> None:
    """POST with graphql_stress_enabled returns JSON body with query."""
    cfg = StressConfig(
        graphql_stress_enabled=True,
        graphql_queries='["query { __typename }"]',
    )
    body, ct = build_request_body(cfg, "https://example.com", True, "uniform")
    assert b"query" in body
    assert b"__typename" in body
    assert ct == "application/json"


def test_effective_rps_spike_during_spike() -> None:
    """During spike phase RPS is multiplied."""
    out = effective_rps_spike(5.0, 10.0, 100, 3.0)
    assert out == 300


def test_effective_rps_spike_after_spike() -> None:
    """After spike phase RPS is base."""
    out = effective_rps_spike(15.0, 10.0, 100, 3.0)
    assert out == 100


def test_effective_rps_spike_base_none() -> None:
    """When base_rps is None returns None."""
    assert effective_rps_spike(5.0, 10.0, None, 3.0) is None


def test_effective_rps_gradual_ramp_start() -> None:
    """At start of ramp RPS is min."""
    out = effective_rps_gradual_ramp(0.0, 60.0, 100, 1000)
    assert out == 100


def test_effective_rps_gradual_ramp_mid() -> None:
    """Mid ramp RPS is between min and max."""
    out = effective_rps_gradual_ramp(30.0, 60.0, 100, 1000)
    assert 100 < out < 1000


def test_effective_rps_gradual_ramp_end() -> None:
    """At end of ramp RPS is max."""
    out = effective_rps_gradual_ramp(60.0, 60.0, 100, 1000)
    assert out == 1000


def test_request_timeout_for_scenario_default() -> None:
    """uniform uses request_timeout_sec."""
    cfg = StressConfig(request_timeout_sec=20.0)
    out = request_timeout_for_scenario(cfg, "uniform")
    assert out == 20.0


def test_request_timeout_for_scenario_connection_saturation() -> None:
    """connection_saturation uses scenario_connection_hold_sec."""
    cfg = StressConfig(scenario_connection_hold_sec=45.0)
    out = request_timeout_for_scenario(cfg, "connection_saturation")
    assert out == 45.0


def test_all_scenarios_non_empty() -> None:
    """ALL_SCENARIOS includes new scenario types."""
    assert "uniform" in ALL_SCENARIOS
    assert "spike" in ALL_SCENARIOS
    assert "gradual_ramp" in ALL_SCENARIOS
    assert "connection_saturation" in ALL_SCENARIOS
    assert "heavy_post" in ALL_SCENARIOS
    assert "force" in ALL_SCENARIOS


def test_url_with_scenario_force_adds_query() -> None:
    """force scenario adds cache_bypass-style query params."""
    url = "https://example.com/path"
    out = url_with_scenario(url, "force")
    assert out != url
    assert "_cb=" in out or "&_cb=" in out


def test_request_timeout_for_scenario_force() -> None:
    """force scenario uses scenario_connection_hold_sec."""
    cfg = StressConfig(scenario_connection_hold_sec=50.0)
    out = request_timeout_for_scenario(cfg, "force")
    assert out == 50.0
