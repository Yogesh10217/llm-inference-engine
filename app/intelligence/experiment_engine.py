import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.intelligence.models import Experiment
from app.intelligence.traffic_splitter import TrafficSplitter
from app.intelligence.metrics import ab_requests_total

logger = logging.getLogger(__name__)

class ExperimentEngine:
    """
    Manages A/B testing configurations (control vs. treatment) and logs assignments.
    """
    
    @staticmethod
    async def get_active_experiments(db: AsyncSession) -> list[Experiment]:
        stmt = select(Experiment).where(Experiment.status == "running")
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def resolve_assignment(experiment: Experiment, request_key: str) -> str | None:
        """
        Determines which provider the request should be routed to for this experiment.
        Weights must sum to 100.
        """
        if experiment.status != "running":
            return None
            
        bucket = TrafficSplitter.get_bucket(request_key)
        
        cumulative = 0
        for provider_id, weight in experiment.weights.items():
            cumulative += weight
            if bucket < cumulative:
                ab_requests_total.labels(
                    experiment_id=experiment.id,
                    treatment_group=provider_id,
                    provider_id=provider_id
                ).inc()
                return provider_id
                
        return None
