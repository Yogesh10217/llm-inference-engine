from dataclasses import dataclass
from typing import Dict

from app.intelligence.quality_engine import QualityEngine
from app.intelligence.adaptive_optimizer import AdaptiveOptimizer
from app.intelligence.provider_health import ProviderHealthTracker, ProviderState

@dataclass
class ProviderScorePolicy:
    """Configurable weights for scoring providers (must sum to 100)"""
    quality_weight: float = 30.0
    latency_weight: float = 20.0
    cost_weight: float = 25.0
    health_weight: float = 10.0
    success_weight: float = 15.0

class ProviderRanker:
    """
    Implements multi-variate scoring based on a configurable ProviderScorePolicy.
    """
    def __init__(
        self,
        quality: QualityEngine,
        optimizer: AdaptiveOptimizer,
        health: ProviderHealthTracker
    ):
        self._quality = quality
        self._optimizer = optimizer
        self._health = health

    def calculate_score(
        self, 
        provider_id: str, 
        estimated_cost: float, 
        policy: ProviderScorePolicy
    ) -> float:
        """
        Calculates a 0-100 score for a provider. Higher is better.
        """
        # 1. Quality (0-100)
        q_score = self._quality.get_score(provider_id)
        
        # 2. Latency (Inverse: lower latency = higher score)
        # Using 1m window for fast reaction
        opt_metrics = self._optimizer.get_metrics(provider_id, "1m")
        lat = opt_metrics.latency if opt_metrics else 500.0 # Default 500ms
        # Normalize: < 100ms = 100 score, > 2000ms = 0 score
        l_score = max(0.0, min(100.0, 100.0 - ((lat - 100) / 19)))
        
        # 3. Cost (Inverse: lower cost = higher score)
        # Normalize: $0.00 = 100, > $0.10 = 0
        c_score = max(0.0, min(100.0, 100.0 - (estimated_cost * 1000)))
        
        # 4. Health
        h_state = self._health.get_state(provider_id)
        if h_state == ProviderState.HEALTHY:
            h_score = 100.0
        elif h_state == ProviderState.DEGRADED:
            h_score = 50.0
        else:
            h_score = 0.0
            
        # 5. Success
        s_score = opt_metrics.success_rate if opt_metrics else 100.0

        # Weighted sum
        total_score = (
            (q_score * (policy.quality_weight / 100.0)) +
            (l_score * (policy.latency_weight / 100.0)) +
            (c_score * (policy.cost_weight / 100.0)) +
            (h_score * (policy.health_weight / 100.0)) +
            (s_score * (policy.success_weight / 100.0))
        )
        
        return max(0.0, min(100.0, total_score))
