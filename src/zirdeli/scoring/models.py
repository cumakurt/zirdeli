"""Scoring and ranking models."""

from pydantic import BaseModel, Field as PydanticField


class RankedURL(BaseModel):
    """A URL with composite risk score and components."""

    url: str
    rank: int
    score: float
    amplification_ratio: float
    bytes_received: int
    stable_200: bool
    dynamic_content_score: float = 0.0  # heuristic: large response + 200 = potential dynamic
