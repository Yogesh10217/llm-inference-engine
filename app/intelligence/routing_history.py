import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete

from app.intelligence.models import RoutingHistory

logger = logging.getLogger(__name__)

class RoutingHistoryService:
    """
    Manages routing history retention.
    """

    @staticmethod
    async def log_decision(
        db: AsyncSession,
        model_id: str,
        provider_id: str,
        reason: str,
        score: float | None = None,
        estimated_cost: float | None = None,
        latency_ms: float | None = None,
        organization_id: str | None = None,
        workspace_id: str | None = None,
        user_id: str | None = None,
        request_metadata: dict | None = None,
    ):
        """Log a new routing decision asynchronously."""
        history = RoutingHistory(
            model_id=model_id,
            provider_id=provider_id,
            reason=reason,
            score=score,
            estimated_cost=estimated_cost,
            latency_ms=latency_ms,
            organization_id=organization_id,
            workspace_id=workspace_id,
            user_id=user_id,
            request_metadata=request_metadata or {},
        )
        db.add(history)
        await db.commit()

    @staticmethod
    async def cleanup_old_records(db: AsyncSession, days_to_keep: int = 30):
        """Delete routing history older than X days to prevent DB bloat."""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        # SQLite returns naive datetimes, so strip tzinfo for comparison
        cutoff_date = cutoff_date.replace(tzinfo=None)
        stmt = delete(RoutingHistory).where(RoutingHistory.timestamp < cutoff_date)
        result = await db.execute(stmt)
        await db.commit()
        
        logger.info(f"Cleaned up {result.rowcount} routing history records older than {days_to_keep} days.")

    @staticmethod
    async def get_history(db: AsyncSession, limit: int = 100):
        from sqlalchemy import select
        result = await db.execute(select(RoutingHistory).order_by(RoutingHistory.timestamp.desc()).limit(limit))
        return result.scalars().all()
