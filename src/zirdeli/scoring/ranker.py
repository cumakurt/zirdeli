"""
Top-N URL selection by:
- High amplification_ratio
- Large response size (bytes_received)
- Stable 200 OK
- Dynamic content potential (heuristic: large response + 200)
"""

from typing import List

from zirdeli.amplification.models import URLAmplification
from zirdeli.scoring.models import RankedURL


class URLRanker:
    """Ranks URLs by risk (amplification, size, stability) and returns top N."""

    def __init__(
        self,
        top_n: int = 100,
        weight_amplification: float = 0.4,
        weight_size: float = 0.3,
        weight_stable_200: float = 0.2,
        weight_dynamic: float = 0.1,
    ) -> None:
        self.top_n = top_n
        self.weight_amplification = weight_amplification
        self.weight_size = weight_size
        self.weight_stable_200 = weight_stable_200
        self.weight_dynamic = weight_dynamic

    def rank(self, amplifications: List[URLAmplification]) -> List[RankedURL]:
        """
        Score and sort URLs; return top N.
        Normalize amplification and size to [0,1] for composite score.
        """
        if not amplifications:
            return []

        max_ratio = max((a.amplification_ratio for a in amplifications), default=1.0) or 1.0
        max_bytes = max((a.bytes_received for a in amplifications), default=1) or 1

        scored: List[tuple[float, float, URLAmplification]] = []
        for a in amplifications:
            norm_ratio = (a.amplification_ratio / max_ratio) if max_ratio else 0.0
            norm_size = (a.bytes_received / max_bytes) if max_bytes else 0.0
            dynamic = norm_size * (1.0 if a.stable_200 else 0.0)  # heuristic for dynamic content potential
            score = (
                self.weight_amplification * norm_ratio
                + self.weight_size * norm_size
                + self.weight_stable_200 * (1.0 if a.stable_200 else 0.0)
                + self.weight_dynamic * dynamic
            )
            scored.append((score, dynamic, a))

        scored.sort(key=lambda x: -x[0])
        top = scored[: self.top_n]

        return [
            RankedURL(
                url=a.url,
                rank=i + 1,
                score=score,
                amplification_ratio=a.amplification_ratio,
                bytes_received=a.bytes_received,
                stable_200=a.stable_200,
                dynamic_content_score=dynamic,
            )
            for i, (score, dynamic, a) in enumerate(top)
        ]
