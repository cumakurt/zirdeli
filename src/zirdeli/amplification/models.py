"""Amplification data models."""

from pydantic import BaseModel, Field as PydanticField


class URLAmplification(BaseModel):
    """Per-URL amplification: ratio and raw bytes."""

    url: str
    bytes_sent: int = 0
    bytes_received: int = 0
    amplification_ratio: float = 0.0
    requests_sent: int = 0
    responses_received: int = 0
    avg_response_time_ms: float = 0.0
    max_response_time_ms: float = 0.0
    primary_status: int = 0  # most common status code
    stable_200: bool = False
