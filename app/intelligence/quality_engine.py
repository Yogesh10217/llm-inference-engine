import logging
from typing import Dict

from app.intelligence.metrics import provider_quality_score

logger = logging.getLogger(__name__)

class QualityEngine:
    """
    Maintains a 0-100 quality score per provider, aggregating data from the
    Feedback Engine and Evaluation Framework.
    """
    def __init__(self):
        self._scores: Dict[str, float] = {}

    def get_score(self, provider_id: str) -> float:
        return self._scores.get(provider_id, 80.0) # Default to 80

    def set_score(self, provider_id: str, score: float):
        score = max(0.0, min(100.0, score))
        self._scores[provider_id] = score
        provider_quality_score.labels(provider_id=provider_id).set(score)

    def apply_penalty(self, provider_id: str, penalty: float):
        current = self.get_score(provider_id)
        self.set_score(provider_id, current - penalty)

    def process_feedback(self, provider_id: str, is_positive: bool, weight: float = 1.0):
        current = self.get_score(provider_id)
        adjustment = 2.0 * weight if is_positive else -5.0 * weight
        self.set_score(provider_id, current + adjustment)
