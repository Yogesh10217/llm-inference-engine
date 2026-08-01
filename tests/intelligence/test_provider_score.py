import pytest
from app.intelligence.provider_score import ProviderRanker, ProviderScorePolicy
from app.intelligence.quality_engine import QualityEngine
from app.intelligence.adaptive_optimizer import AdaptiveOptimizer
from app.intelligence.provider_health import ProviderHealthTracker

def test_provider_score_calculation():
    quality = QualityEngine()
    optimizer = AdaptiveOptimizer()
    health = ProviderHealthTracker()
    ranker = ProviderRanker(quality=quality, optimizer=optimizer, health=health)
    
    policy = ProviderScorePolicy(
        quality_weight=40.0,
        latency_weight=30.0,
        cost_weight=10.0,
        health_weight=20.0,
        success_weight=0.0
    )
    
    # Normally these metrics would come from Prometheus or cache
    # The ranker currently returns default scores (base 100) if no metrics exist
    
    score1 = ranker.calculate_score("openai", estimated_cost=0.01, policy=policy)
    score2 = ranker.calculate_score("anthropic", estimated_cost=0.05, policy=policy)
    
    # For now, it should just return float scores
    assert isinstance(score1, float)
    assert isinstance(score2, float)
