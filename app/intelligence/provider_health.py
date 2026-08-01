from enum import Enum
from dataclasses import dataclass
from typing import Dict
from datetime import datetime, timezone

def _now():
    return datetime.now(timezone.utc)

class ProviderState(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    MAINTENANCE = "maintenance"

@dataclass
class HealthStatus:
    state: ProviderState = ProviderState.HEALTHY
    last_updated: datetime = _now()
    error_message: str | None = None

class ProviderHealthTracker:
    """
    Tracks robust health states of providers.
    """
    def __init__(self):
        self._statuses: Dict[str, HealthStatus] = {}

    def get_state(self, provider_id: str) -> ProviderState:
        if provider_id not in self._statuses:
            return ProviderState.HEALTHY
        return self._statuses[provider_id].state

    def set_state(self, provider_id: str, state: ProviderState, message: str | None = None):
        self._statuses[provider_id] = HealthStatus(
            state=state,
            last_updated=_now(),
            error_message=message
        )
        
    def is_routable(self, provider_id: str) -> bool:
        state = self.get_state(provider_id)
        # We can route to degraded (with penalty), but not unavailable or maintenance.
        return state in (ProviderState.HEALTHY, ProviderState.DEGRADED)

    def get_all_states(self) -> Dict[str, HealthStatus]:
        return self._statuses
