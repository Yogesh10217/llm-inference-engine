import pytest
from app.intelligence.canary_engine import CanaryEngine
from app.intelligence.models import CanaryConfig

def test_canary_engine_routing():
    engine = CanaryEngine()
    
    canary = CanaryConfig(
        id="canary-1",
        target_provider_id="openai",
        rollout_percentage=50,
        is_active=True
    )
    
    # Using a deterministic hash logic for tests:
    # A request key either falls below 50 or above 50 in modulo 100 hash.
    # We will test multiple keys to ensure both branches can be hit.
    
    # We don't need async tests for pure logic
    should_route_true = False
    should_route_false = False
    
    for i in range(100):
        key = f"user-{i}"
        res = engine.should_route_to_canary(canary, key)
        if res:
            should_route_true = True
        else:
            should_route_false = True
            
    assert should_route_true and should_route_false
