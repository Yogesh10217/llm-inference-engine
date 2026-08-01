import pytest
from app.intelligence.provider_health import ProviderHealthTracker, ProviderState

def test_provider_health_tracker():
    tracker = ProviderHealthTracker()
    
    # Default is healthy
    assert tracker.get_state("openai") == ProviderState.HEALTHY
    assert tracker.is_routable("openai") == True
    
    # Set to degraded
    tracker.set_state("openai", ProviderState.DEGRADED, "Slow latency")
    assert tracker.get_state("openai") == ProviderState.DEGRADED
    assert tracker.is_routable("openai") == True
    
    # Set to unavailable
    tracker.set_state("openai", ProviderState.UNAVAILABLE, "Down")
    assert tracker.get_state("openai") == ProviderState.UNAVAILABLE
    assert tracker.is_routable("openai") == False
    
    # Get all states
    states = tracker.get_all_states()
    assert "openai" in states
    assert states["openai"].state == ProviderState.UNAVAILABLE
