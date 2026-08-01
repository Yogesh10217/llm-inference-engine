import pytest
from app.intelligence.policy_engine import PolicyEngine, PolicyPriority

def test_policy_engine_overrides():
    engine = PolicyEngine()
    engine.set_org_policy("org1", "openai")
    
    # 1. Request Override wins
    override = engine.get_override(model_id="gpt-4", org_id="org1", request_override="anthropic")
    assert override is not None
    assert override.provider_id == "anthropic"
    assert override.priority == PolicyPriority.REQUEST_OVERRIDE

    # 2. Experiment wins if no request override
    override = engine.get_override(model_id="gpt-4", org_id="org1", experiment_provider="google")
    assert override is not None
    assert override.provider_id == "google"
    assert override.priority == PolicyPriority.EXPERIMENT

    # 3. Org policy wins if nothing else
    override = engine.get_override(model_id="gpt-4", org_id="org1")
    assert override is not None
    assert override.provider_id == "openai"
    assert override.priority == PolicyPriority.ORGANIZATION

    # 4. No policy matches
    override = engine.get_override(model_id="gpt-4", org_id="org2")
    assert override is None

def test_get_all_policies():
    engine = PolicyEngine()
    engine.set_org_policy("org1", "openai")
    
    policies = engine.get_all_policies()
    assert "org1" in policies["org_policies"]
    assert policies["org_policies"]["org1"] == "openai"
