import logging
from sqlalchemy.ext.asyncio import AsyncSession
from typing import TYPE_CHECKING, List
import uuid

from app.routing.routing_strategy import RoutingStrategy
from app.routing.request_router import RoutingRequest
from app.registry.model_metadata import ModelMetadata

from app.intelligence.policy_engine import PolicyEngine
from app.intelligence.experiment_engine import ExperimentEngine
from app.intelligence.canary_engine import CanaryEngine
from app.intelligence.cost_engine import CostEngine
from app.intelligence.provider_score import ProviderRanker, ProviderScorePolicy
from app.intelligence.provider_health import ProviderHealthTracker
from app.intelligence.model_catalog import ModelCatalog
from app.intelligence.metrics import routing_decisions_total
from app.billing.plan_service import SubscriptionService, PlanService

if TYPE_CHECKING:
    from app.core.database import AsyncSessionLocal

logger = logging.getLogger(__name__)

class DecisionEngine(RoutingStrategy):
    """
    Intelligent routing strategy that orchestrates Policies, Experiments,
    Canaries, and Adaptive Scoring to select the optimal provider.
    """
    def __init__(
        self,
        db_maker, # callable returning AsyncSession
        policy_engine: PolicyEngine,
        experiment_engine: ExperimentEngine,
        canary_engine: CanaryEngine,
        cost_engine: CostEngine,
        provider_ranker: ProviderRanker,
        health_tracker: ProviderHealthTracker,
        model_catalog: ModelCatalog,
        subscription_service: SubscriptionService,
        plan_service: PlanService
    ):
        self._db_maker = db_maker
        self._policy = policy_engine
        self._experiment = experiment_engine
        self._canary = canary_engine
        self._cost = cost_engine
        self._ranker = provider_ranker
        self._health = health_tracker
        self._catalog = model_catalog
        self._subscription = subscription_service
        self._plan = plan_service

    async def determine_provider_name(self, *, model: ModelMetadata | None, request: RoutingRequest | None = None) -> str:
        if not model or not request:
            raise ValueError("Model and Request are required for intelligent routing")
            
        request_key = request.metadata.get("user_id") or request.metadata.get("workspace_id") or str(uuid.uuid4())
        
        # Determine available providers for this model
        available_entries = self._catalog.get_providers_for_model(request.model_id)
        if not available_entries:
            # Fallback to model's default if catalog is empty
            return model.provider
            
        routable_providers = [
            e.provider_id for e in available_entries 
            if self._health.is_routable(e.provider_id)
        ]
        
        if not routable_providers:
            # Fallback
            return model.provider

        # 1. Policy Overrides
        override = self._policy.get_override(
            model_id=request.model_id,
            org_id=request.metadata.get("organization_id"),
            workspace_id=request.metadata.get("workspace_id"),
            user_id=request.metadata.get("user_id"),
            request_override=request.metadata.get("requested_provider")
        )
        if override and override.provider_id in routable_providers:
            routing_decisions_total.labels(
                provider_id=override.provider_id, model_id=request.model_id, reason=override.reason
            ).inc()
            return override.provider_id

        async with self._db_maker() as db:
            # 2. A/B Experiments
            experiments = await self._experiment.get_active_experiments(db)
            for exp in experiments:
                # In a real app we'd filter experiments by model, but simplifying here
                provider_id = self._experiment.resolve_assignment(exp, request_key)
                if provider_id and provider_id in routable_providers:
                    routing_decisions_total.labels(
                        provider_id=provider_id, model_id=request.model_id, reason="ab_experiment"
                    ).inc()
                    return provider_id
                    
            # 3. Canaries
            canaries = await self._canary.get_active_canaries(db)
            for canary in canaries:
                if canary.target_provider_id in routable_providers:
                    if self._canary.should_route_to_canary(canary, request_key):
                        routing_decisions_total.labels(
                            provider_id=canary.target_provider_id, model_id=request.model_id, reason="canary_rollout"
                        ).inc()
                        return canary.target_provider_id

        # 4. Adaptive Scoring (Fallback)
        # Apply cost constraints if defined
        max_cost = request.metadata.get("max_cost")
        if max_cost:
            routable_providers = self._cost.filter_by_max_cost(request, routable_providers, float(max_cost))
            if not routable_providers:
                return model.provider # Over budget, fallback

        # Determine Tenant Policy Dynamically
        tenant_tier = "enterprise" # default
        org_id = request.metadata.get("organization_id")
        if org_id:
            sub = await self._subscription.get_active_subscription(org_id)
            if sub:
                plan = await self._plan.get_plan(sub.plan_id)
                if plan:
                    tenant_tier = plan.name.lower()
                    
        if tenant_tier == "free":
            policy = ProviderScorePolicy(quality_weight=15.0, latency_weight=20.0, cost_weight=55.0, health_weight=10.0, success_weight=0.0)
        elif tenant_tier == "pro":
            policy = ProviderScorePolicy(quality_weight=25.0, latency_weight=30.0, cost_weight=30.0, health_weight=15.0, success_weight=0.0)
        else:
            # Business / Enterprise / Default
            policy = ProviderScorePolicy(quality_weight=40.0, latency_weight=30.0, cost_weight=10.0, health_weight=20.0, success_weight=0.0)

        best_provider = None
        best_score = -1.0
        
        for pid in routable_providers:
            est_cost = self._cost.estimate_cost(request, pid)
            score = self._ranker.calculate_score(pid, est_cost, policy)
            if score > best_score:
                best_score = score
                best_provider = pid

        winner = best_provider or model.provider
        routing_decisions_total.labels(
            provider_id=winner, model_id=request.model_id, reason="adaptive_score"
        ).inc()
        return winner
