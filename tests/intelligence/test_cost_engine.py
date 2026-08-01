import pytest
from app.intelligence.cost_engine import CostEngine
from app.intelligence.model_catalog import ModelCatalog, ModelEntry, ModelPricing
from app.routing.request_router import RoutingRequest

def test_cost_engine_estimation():
    catalog = ModelCatalog()
    catalog.register_model(ModelEntry(
        model_id="gpt-4", provider_id="openai",
        pricing=ModelPricing(prompt_tokens_per_1k=0.03, completion_tokens_per_1k=0.06)
    ))
    
    engine = CostEngine(catalog)
    request = RoutingRequest(model_id="gpt-4", metadata={"prompt_tokens": 1000, "max_tokens": 1000})
    
    # Estimate cost
    cost = engine.estimate_cost(request, "openai")
    assert isinstance(cost, float)
    
    # Filter by max cost
    # Since cost is 0.09, setting max_cost to 0.10 should keep it, setting to 0.05 should filter it
    assert engine.filter_by_max_cost(request, ["openai"], 0.10) == ["openai"]
    assert engine.filter_by_max_cost(request, ["openai"], 0.01) == []
