import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.intelligence.models import CanaryConfig
from app.intelligence.traffic_splitter import TrafficSplitter
from app.intelligence.metrics import canary_requests_total

logger = logging.getLogger(__name__)

class CanaryEngine:
    """
    Handles fractional rollouts (1%, 5%, 50%) and triggers automatic rollbacks
    if error rates spike.
    """

    @staticmethod
    async def get_active_canaries(db: AsyncSession) -> list[CanaryConfig]:
        stmt = select(CanaryConfig).where(CanaryConfig.is_active == True)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def should_route_to_canary(canary: CanaryConfig, request_key: str) -> bool:
        """
        Determines if the request should be routed to the canary provider.
        """
        if not canary.is_active:
            return False
            
        if TrafficSplitter.is_in_rollout(request_key, canary.rollout_percentage):
            canary_requests_total.labels(
                provider_id=canary.target_provider_id,
                canary_id=canary.id
            ).inc()
            return True
            
        return False

    @staticmethod
    async def check_rollback_conditions(db: AsyncSession, canary: CanaryConfig, metrics: dict):
        """
        Checks if the canary should be automatically rolled back based on metrics.
        metrics is expected to be a dictionary containing:
        - error_rate
        - latency_increase
        - cost_increase
        - success_rate
        """
        rollback_reasons = []
        
        if canary.max_error_rate and metrics.get("error_rate", 0) > canary.max_error_rate:
            rollback_reasons.append(f"Error rate {metrics['error_rate']} exceeded max {canary.max_error_rate}")
            
        if canary.max_latency_increase and metrics.get("latency_increase", 0) > canary.max_latency_increase:
            rollback_reasons.append(f"Latency increase {metrics['latency_increase']} exceeded max {canary.max_latency_increase}")
            
        if canary.max_cost_increase and metrics.get("cost_increase", 0) > canary.max_cost_increase:
            rollback_reasons.append(f"Cost increase {metrics['cost_increase']} exceeded max {canary.max_cost_increase}")
            
        if canary.min_success_rate and metrics.get("success_rate", 100) < canary.min_success_rate:
            rollback_reasons.append(f"Success rate {metrics['success_rate']} below min {canary.min_success_rate}")
            
        if rollback_reasons:
            canary.is_active = False
            await db.commit()
            logger.warning(f"Automatically rolled back Canary {canary.id} for {canary.target_provider_id}. Reasons: {', '.join(rollback_reasons)}")
