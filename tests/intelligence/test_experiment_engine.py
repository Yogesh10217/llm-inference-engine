import pytest
from app.intelligence.experiment_engine import ExperimentEngine
from app.intelligence.models import Experiment

def test_experiment_engine_resolution():
    engine = ExperimentEngine()
    
    experiment = Experiment(
        id="exp-1",
        name="A/B Test Providers",
        status="running",
        weights={"openai": 50, "anthropic": 50}
    )
    
    # Resolving assignments
    assigned_openai = 0
    assigned_anthropic = 0
    
    for i in range(100):
        key = f"user-{i}"
        provider = engine.resolve_assignment(experiment, key)
        if provider == "openai":
            assigned_openai += 1
        elif provider == "anthropic":
            assigned_anthropic += 1
            
    assert assigned_openai > 0
    assert assigned_anthropic > 0
    assert assigned_openai + assigned_anthropic == 100
