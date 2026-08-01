import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.intelligence.models import ProviderFeedback
from app.intelligence.metrics import feedback_total
from app.intelligence.quality_engine import QualityEngine

logger = logging.getLogger(__name__)

class FeedbackEngine:
    """
    Stores human-in-the-loop feedback and updates the QualityEngine.
    """
    def __init__(self, quality_engine: QualityEngine):
        self._quality = quality_engine

    async def record_feedback(
        self,
        db: AsyncSession,
        provider_id: str,
        model_id: str,
        user_id: str | None = None,
        stars: int | None = None,
        thumbs_up: bool | None = None,
        tags: list[str] | None = None,
        reason: str | None = None,
        free_text: str | None = None,
    ):
        feedback = ProviderFeedback(
            provider_id=provider_id,
            model_id=model_id,
            user_id=user_id,
            stars=stars,
            thumbs_up=thumbs_up,
            tags=tags,
            reason=reason,
            free_text=free_text
        )
        db.add(feedback)
        await db.commit()
        
        sentiment = "neutral"
        if thumbs_up is True or (stars and stars >= 4):
            sentiment = "positive"
            self._quality.process_feedback(provider_id, True)
        elif thumbs_up is False or (stars and stars <= 2):
            sentiment = "negative"
            self._quality.process_feedback(provider_id, False)

        feedback_total.labels(provider_id=provider_id, model_id=model_id, sentiment=sentiment).inc()
        logger.info(f"Recorded {sentiment} feedback for {provider_id}/{model_id}")
