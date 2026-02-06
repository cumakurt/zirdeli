"""
Professional performance metrics calculations.
Percentiles, Apdex score, and statistical aggregations.
"""

from typing import List, Optional, Tuple
import random


def calculate_percentiles(
    values: List[float],
    percentiles: Optional[List[int]] = None,
) -> dict:
    """
    Calculate percentiles from a list of values.
    Returns dict with p50, p95, p99, min, max, avg.
    Uses linear interpolation for percentiles.
    """
    if percentiles is None:
        percentiles = [50, 95, 99]
    if not values:
        return {
            "p50": 0.0, "p95": 0.0, "p99": 0.0,
            "min": 0.0, "max": 0.0, "avg": 0.0
        }
    
    sorted_values = sorted(values)
    n = len(sorted_values)
    
    result = {
        "min": sorted_values[0],
        "max": sorted_values[-1],
        "avg": sum(sorted_values) / n,
    }
    
    for p in percentiles:
        if p < 0 or p > 100:
            continue
        if n == 1:
            result[f"p{p}"] = sorted_values[0]
            continue
        
        # Linear interpolation
        rank = (p / 100) * (n - 1)
        lower_idx = int(rank)
        upper_idx = min(lower_idx + 1, n - 1)
        fraction = rank - lower_idx
        
        result[f"p{p}"] = sorted_values[lower_idx] + fraction * (sorted_values[upper_idx] - sorted_values[lower_idx])
    
    return result


def calculate_apdex(response_times_ms: List[float], threshold_ms: float = 500.0) -> float:
    """
    Calculate Apdex (Application Performance Index) score.
    
    Apdex = (Satisfied + Tolerating*0.5) / Total
    
    - Satisfied: response time <= T (threshold)
    - Tolerating: T < response time <= 4T
    - Frustrated: response time > 4T
    
    Returns a value between 0.0 and 1.0.
    """
    if not response_times_ms or threshold_ms <= 0:
        return 0.0
    
    satisfied = 0
    tolerating = 0
    frustrated = 0
    tolerating_threshold = threshold_ms * 4
    
    for rt in response_times_ms:
        if rt <= threshold_ms:
            satisfied += 1
        elif rt <= tolerating_threshold:
            tolerating += 1
        else:
            frustrated += 1
    
    total = satisfied + tolerating + frustrated
    if total == 0:
        return 0.0
    
    apdex = (satisfied + tolerating * 0.5) / total
    return round(apdex, 4)


def apdex_rating(score: float) -> str:
    """Return human-readable Apdex rating."""
    if score >= 0.94:
        return "Excellent"
    elif score >= 0.85:
        return "Good"
    elif score >= 0.70:
        return "Fair"
    elif score >= 0.50:
        return "Poor"
    else:
        return "Unacceptable"


def sample_values(values: List[float], max_samples: int = 10000) -> List[float]:
    """
    Sample values if list is too large to avoid memory issues.
    Uses reservoir sampling for uniform distribution.
    """
    if len(values) <= max_samples:
        return values
    
    # Reservoir sampling
    sampled = values[:max_samples]
    for i in range(max_samples, len(values)):
        j = random.randint(0, i)
        if j < max_samples:
            sampled[j] = values[i]
    
    return sampled


def get_slowest_urls(url_times: List[Tuple[str, float]], top_n: int = 10) -> List[dict]:
    """
    Get the N slowest URLs with their response times.
    Returns list of {"url": str, "response_time_ms": float}.
    """
    if not url_times:
        return []
    
    sorted_urls = sorted(url_times, key=lambda x: x[1], reverse=True)[:top_n]
    return [{"url": url, "response_time_ms": round(ms, 2)} for url, ms in sorted_urls]
