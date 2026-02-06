"""Tests for utils/metrics.py - professional performance calculations."""

import pytest
from zirdeli.utils.metrics import (
    calculate_percentiles,
    calculate_apdex,
    apdex_rating,
    sample_values,
    get_slowest_urls,
)


class TestCalculatePercentiles:
    """Test percentile calculations."""

    def test_empty_values_returns_zeros(self):
        """Empty input should return zeros."""
        result = calculate_percentiles([])
        assert result["p50"] == 0.0
        assert result["p95"] == 0.0
        assert result["p99"] == 0.0
        assert result["min"] == 0.0
        assert result["max"] == 0.0
        assert result["avg"] == 0.0

    def test_single_value(self):
        """Single value should be returned for all percentiles."""
        result = calculate_percentiles([100.0])
        assert result["p50"] == 100.0
        assert result["p95"] == 100.0
        assert result["p99"] == 100.0
        assert result["min"] == 100.0
        assert result["max"] == 100.0
        assert result["avg"] == 100.0

    def test_multiple_values_correct_percentiles(self):
        """Multiple values should calculate correct percentiles."""
        # Values 1-100, p50 should be ~50, p95 should be ~95, p99 should be ~99
        values = list(range(1, 101))
        result = calculate_percentiles(values)
        assert 49 <= result["p50"] <= 51
        assert 94 <= result["p95"] <= 96
        assert 98 <= result["p99"] <= 100
        assert result["min"] == 1
        assert result["max"] == 100
        assert result["avg"] == 50.5

    def test_unordered_input(self):
        """Input should be sorted internally."""
        values = [100.0, 1.0, 50.0]
        result = calculate_percentiles(values)
        assert result["min"] == 1.0
        assert result["max"] == 100.0


class TestCalculateApdex:
    """Test Apdex score calculations."""

    def test_empty_returns_zero(self):
        """Empty list should return 0.0."""
        assert calculate_apdex([]) == 0.0

    def test_all_satisfied(self):
        """All responses under threshold should return 1.0."""
        values = [100, 200, 300, 400, 500]  # All <= 500ms threshold
        assert calculate_apdex(values, threshold_ms=500.0) == 1.0

    def test_all_frustrated(self):
        """All responses over 4*threshold should return 0.0."""
        values = [2100, 3000, 4000]  # All > 4*500 = 2000ms
        assert calculate_apdex(values, threshold_ms=500.0) == 0.0

    def test_mixed_responses(self):
        """Mixed responses should calculate Apdex correctly."""
        # 1 satisfied, 1 tolerating, 1 frustrated
        values = [100, 1000, 3000]  # <500, 500-2000, >2000
        # Apdex = (1 + 0.5) / 3 = 0.5
        assert calculate_apdex(values, threshold_ms=500.0) == 0.5

    def test_tolerating_counts_half(self):
        """Tolerating responses should count as 0.5."""
        values = [1000, 1500]  # Both in 500-2000 range
        # Apdex = (0 + 0.5*2) / 2 = 0.5
        assert calculate_apdex(values, threshold_ms=500.0) == 0.5


class TestApdexRating:
    """Test Apdex rating text."""

    def test_excellent(self):
        assert apdex_rating(0.95) == "Excellent"
        assert apdex_rating(1.0) == "Excellent"

    def test_good(self):
        assert apdex_rating(0.90) == "Good"
        assert apdex_rating(0.85) == "Good"

    def test_fair(self):
        assert apdex_rating(0.75) == "Fair"
        assert apdex_rating(0.70) == "Fair"

    def test_poor(self):
        assert apdex_rating(0.60) == "Poor"
        assert apdex_rating(0.50) == "Poor"

    def test_unacceptable(self):
        assert apdex_rating(0.40) == "Unacceptable"
        assert apdex_rating(0.0) == "Unacceptable"


class TestSampleValues:
    """Test value sampling for large datasets."""

    def test_small_list_unchanged(self):
        """Small lists should not be sampled."""
        values = [1.0, 2.0, 3.0]
        result = sample_values(values, max_samples=100)
        assert len(result) == 3
        assert sorted(result) == sorted(values)

    def test_large_list_sampled(self):
        """Large lists should be reduced to max_samples."""
        values = list(range(10000))
        result = sample_values(values, max_samples=100)
        assert len(result) == 100


class TestGetSlowestUrls:
    """Test slowest URL extraction."""

    def test_empty_returns_empty(self):
        """Empty input should return empty list."""
        assert get_slowest_urls([]) == []

    def test_returns_slowest(self):
        """Should return N slowest URLs."""
        url_times = [
            ("http://fast.com", 100.0),
            ("http://slow.com", 500.0),
            ("http://medium.com", 250.0),
        ]
        result = get_slowest_urls(url_times, top_n=2)
        assert len(result) == 2
        assert result[0]["url"] == "http://slow.com"
        assert result[1]["url"] == "http://medium.com"

    def test_respects_top_n(self):
        """Should limit results to top_n."""
        url_times = [(f"http://url{i}.com", float(i)) for i in range(100)]
        result = get_slowest_urls(url_times, top_n=10)
        assert len(result) == 10
