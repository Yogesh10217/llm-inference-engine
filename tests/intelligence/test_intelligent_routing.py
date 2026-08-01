import pytest
from unittest.mock import AsyncMock, MagicMock
from app.intelligence.decision_engine import DecisionEngine
from app.intelligence.policy_engine import PolicyEngine, PolicyOverride, PolicyPriority
from app.intelligence.experiment_engine import ExperimentEngine
from app.intelligence.canary_engine import CanaryEngine
from app.intelligence.cost_engine import CostEngine
from app.intelligence.provider_score import ProviderRanker
from app.intelligence.provider_health import ProviderHealthTracker, ProviderState
from app.intelligence.model_catalog import ModelCatalog, ModelEntry
from app.routing.request_router import RoutingRequest
from app.registry.model_metadata import ModelMetadata

@pytest.fixture
def mock_engines():
    from app.billing.plan_service import SubscriptionService, PlanService
    return {
        "policy": MagicMock(spec=PolicyEngine),
        "experiment": AsyncMock(spec=ExperimentEngine),
        "canary": AsyncMock(spec=CanaryEngine),
        "cost": MagicMock(spec=CostEngine),
        "ranker": MagicMock(spec=ProviderRanker),
        "health": MagicMock(spec=ProviderHealthTracker),
        "catalog": MagicMock(spec=ModelCatalog),
        "db_maker": MagicMock(),
        "subscription": AsyncMock(spec=SubscriptionService),
        "plan": AsyncMock(spec=PlanService)
    }

@pytest.fixture
def decision_engine(mock_engines):
    db_ctx = AsyncMock()
    db_ctx.__aenter__.return_value = AsyncMock()
    mock_engines["db_maker"].return_value = db_ctx
    
    # Setup default mock for tier
    mock_engines["subscription"].get_active_subscription.return_value = None
    mock_engines["plan"].get_plan.return_value = None
    
    return DecisionEngine(
        db_maker=mock_engines["db_maker"],
        policy_engine=mock_engines["policy"],
        experiment_engine=mock_engines["experiment"],
        canary_engine=mock_engines["canary"],
        cost_engine=mock_engines["cost"],
        provider_ranker=mock_engines["ranker"],
        health_tracker=mock_engines["health"],
        model_catalog=mock_engines["catalog"],
        subscription_service=mock_engines["subscription"],
        plan_service=mock_engines["plan"]
    )

@pytest.mark.asyncio
async def test_policy_override(decision_engine, mock_engines):
    # Setup
    model = ModelMetadata(id="test-model", provider="default-provider")
    request = RoutingRequest(model_id="test-model", metadata={"requested_provider": "openai"})
    
    # Catalog has openai and anthropic
    mock_engines["catalog"].get_providers_for_model.return_value = [
        ModelEntry("test-model", "openai"),
        ModelEntry("test-model", "anthropic")
    ]
    mock_engines["health"].is_routable.return_value = True
    
    # Policy returns override
    mock_engines["policy"].get_override.return_value = PolicyOverride(PolicyPriority.REQUEST_OVERRIDE, "openai", "request")
    
    # Execute
    winner = await decision_engine.determine_provider_name(model=model, request=request)
    
    # Verify
    assert winner == "openai"
    mock_engines["policy"].get_override.assert_called_once()
    
@pytest.mark.asyncio
async def test_adaptive_fallback(decision_engine, mock_engines):
    # Setup
    model = ModelMetadata(id="test-model", provider="default-provider")
    request = RoutingRequest(model_id="test-model", metadata={})
    
    mock_engines["catalog"].get_providers_for_model.return_value = [
        ModelEntry("test-model", "openai"),
        ModelEntry("test-model", "anthropic")
    ]
    mock_engines["health"].is_routable.return_value = True
    
    # No policy, experiment, canary
    mock_engines["policy"].get_override.return_value = None
    mock_engines["experiment"].get_active_experiments.return_value = []
    mock_engines["canary"].get_active_canaries.return_value = []
    
    # Cost engine passes both
    mock_engines["cost"].filter_by_max_cost.side_effect = lambda req, provs, cost: provs
    mock_engines["cost"].estimate_cost.return_value = 0.05
    
    # Ranker prefers anthropic
    def mock_calc(pid, cost, policy):
        return 90.0 if pid == "anthropic" else 80.0
    mock_engines["ranker"].calculate_score.side_effect = mock_calc
    
    # Execute
    winner = await decision_engine.determine_provider_name(model=model, request=request)
    
    # Verify
    assert winner == "anthropic"
