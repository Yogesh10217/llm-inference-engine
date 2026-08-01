import time
from typing import Dict, Literal
from app.intelligence.metrics import (
    provider_latency_ms, provider_success_rate,
    provider_failure_rate, provider_penalties_total
)

WindowSize = Literal["1m", "5m", "15m", "1h", "24h"]

class RollingMetrics:
    def __init__(self, alpha: float):
        self.alpha = alpha
        self.latency: float = 0.0
        self.success_rate: float = 100.0
        self.failure_rate: float = 0.0
        self.initialized: bool = False

    def update(self, latency_ms: float, is_success: bool):
        if not self.initialized:
            self.latency = latency_ms
            self.success_rate = 100.0 if is_success else 0.0
            self.failure_rate = 0.0 if is_success else 100.0
            self.initialized = True
        else:
            self.latency = (self.alpha * latency_ms) + ((1 - self.alpha) * self.latency)
            success_val = 100.0 if is_success else 0.0
            fail_val = 0.0 if is_success else 100.0
            self.success_rate = (self.alpha * success_val) + ((1 - self.alpha) * self.success_rate)
            self.failure_rate = (self.alpha * fail_val) + ((1 - self.alpha) * self.failure_rate)

class AdaptiveOptimizer:
    """
    Maintains rolling windows and calculates EMA for latency and success rate.
    Triggers dynamic ranking penalties.
    """
    
    # alphas mapped roughly to decay factors for the time windows
    _ALPHAS = {
        "1m": 0.5,
        "5m": 0.2,
        "15m": 0.1,
        "1h": 0.05,
        "24h": 0.01
    }

    def __init__(self):
        self._provider_windows: Dict[str, Dict[WindowSize, RollingMetrics]] = {}

    def _ensure_provider(self, provider_id: str):
        if provider_id not in self._provider_windows:
            self._provider_windows[provider_id] = {
                w: RollingMetrics(alpha) for w, alpha in self._ALPHAS.items()
            }

    def record_request(self, provider_id: str, latency_ms: float, is_success: bool):
        """Record a completed request to update all EMAs."""
        self._ensure_provider(provider_id)
        
        for window, metrics in self._provider_windows[provider_id].items():
            metrics.update(latency_ms, is_success)
            
            # Update Prometheus
            provider_latency_ms.labels(provider_id=provider_id, window=window).set(metrics.latency)
            provider_success_rate.labels(provider_id=provider_id, window=window).set(metrics.success_rate)
            provider_failure_rate.labels(provider_id=provider_id, window=window).set(metrics.failure_rate)
            
            # Simple threshold for a penalty (just for metrics tracking, actual penalty is calculated in provider_score)
            if metrics.failure_rate > 50.0 and window == "1m":
                provider_penalties_total.labels(provider_id=provider_id, reason="high_failure_rate_1m").inc()

    def get_metrics(self, provider_id: str, window: WindowSize) -> RollingMetrics | None:
        if provider_id not in self._provider_windows:
            return None
        return self._provider_windows[provider_id].get(window)
