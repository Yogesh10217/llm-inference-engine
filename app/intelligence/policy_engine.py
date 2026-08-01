from dataclasses import dataclass
from typing import Optional
from enum import IntEnum

class PolicyPriority(IntEnum):
    SYSTEM_DEFAULT = 1
    ORGANIZATION = 2
    WORKSPACE = 3
    USER = 4
    EXPERIMENT = 5
    REQUEST_OVERRIDE = 6

@dataclass
class PolicyOverride:
    priority: PolicyPriority
    provider_id: str
    reason: str

class PolicyEngine:
    """
    Evaluates rule-based overrides and resolves conflicts based on Priority.
    """
    def __init__(self):
        # Maps target object id (e.g. org_id, workspace_id, user_id) to an override rule
        self._org_policies: dict[str, str] = {}
        self._workspace_policies: dict[str, str] = {}
        self._user_policies: dict[str, str] = {}
        self._system_defaults: dict[str, str] = {} # Map model_id to default provider

    def set_org_policy(self, org_id: str, provider_id: str):
        self._org_policies[org_id] = provider_id

    def get_override(
        self,
        model_id: str,
        org_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        user_id: Optional[str] = None,
        request_override: Optional[str] = None,
        experiment_provider: Optional[str] = None
    ) -> PolicyOverride | None:
        """
        Evaluates policies in strict cascading order (Highest priority wins).
        """
        if request_override:
            return PolicyOverride(PolicyPriority.REQUEST_OVERRIDE, request_override, "request_override")
            
        if experiment_provider:
            return PolicyOverride(PolicyPriority.EXPERIMENT, experiment_provider, "ab_experiment")
            
        if user_id and user_id in self._user_policies:
            return PolicyOverride(PolicyPriority.USER, self._user_policies[user_id], "user_policy")
            
        if workspace_id and workspace_id in self._workspace_policies:
            return PolicyOverride(PolicyPriority.WORKSPACE, self._workspace_policies[workspace_id], "workspace_policy")
            
        if org_id and org_id in self._org_policies:
            return PolicyOverride(PolicyPriority.ORGANIZATION, self._org_policies[org_id], "org_policy")
            
        if model_id in self._system_defaults:
            return PolicyOverride(PolicyPriority.SYSTEM_DEFAULT, self._system_defaults[model_id], "system_default")
            
        return None

    def get_all_policies(self) -> dict:
        return {
            "org_policies": self._org_policies,
            "workspace_policies": self._workspace_policies,
            "user_policies": self._user_policies,
            "system_defaults": self._system_defaults
        }
