from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional

class ModelLifecycle(str, Enum):
    PREVIEW = "preview"
    GA = "ga"
    DEPRECATED = "deprecated"
    RETIRED = "retired"

@dataclass
class ModelCapabilities:
    vision: bool = False
    embeddings: bool = False
    function_calling: bool = False
    reasoning: bool = False
    context_window: int = 8192

@dataclass
class ModelPricing:
    prompt_tokens_per_1k: float = 0.0
    completion_tokens_per_1k: float = 0.0
    image_price: float = 0.0

@dataclass
class ModelEntry:
    model_id: str
    provider_id: str
    lifecycle: ModelLifecycle = ModelLifecycle.GA
    capabilities: ModelCapabilities = field(default_factory=ModelCapabilities)
    pricing: ModelPricing = field(default_factory=ModelPricing)

class ModelCatalog:
    """
    Dynamic registry tracking capabilities and lifecycle of models across providers.
    """
    def __init__(self):
        self._models: Dict[str, List[ModelEntry]] = {}

    def register_model(self, entry: ModelEntry):
        if entry.model_id not in self._models:
            self._models[entry.model_id] = []
        # Replace if same provider
        self._models[entry.model_id] = [
            m for m in self._models[entry.model_id] if m.provider_id != entry.provider_id
        ]
        self._models[entry.model_id].append(entry)

    def get_providers_for_model(self, model_id: str, include_deprecated: bool = False) -> List[ModelEntry]:
        """Get all providers that support the given model."""
        entries = self._models.get(model_id, [])
        if not include_deprecated:
            entries = [e for e in entries if e.lifecycle in (ModelLifecycle.PREVIEW, ModelLifecycle.GA)]
        return entries
        
    def get_model_entry(self, model_id: str, provider_id: str) -> Optional[ModelEntry]:
        for entry in self._models.get(model_id, []):
            if entry.provider_id == provider_id:
                return entry
        return None

    def get_all_models(self) -> Dict[str, List[ModelEntry]]:
        return self._models

    def get_all_providers(self) -> List[str]:
        providers = set()
        for entries in self._models.values():
            for entry in entries:
                providers.add(entry.provider_id)
        return list(providers)
