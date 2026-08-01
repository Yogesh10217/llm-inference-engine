from app.intelligence.model_catalog import ModelCatalog, ModelEntry
from app.routing.request_router import RoutingRequest
from typing import List

class CostEngine:
    """
    Calculates estimated request costs and filters providers based on constraints.
    """
    def __init__(self, catalog: ModelCatalog):
        self._catalog = catalog

    def estimate_cost(self, request: RoutingRequest, provider_id: str) -> float:
        """
        Calculates estimated cost before inference.
        """
        entry = self._catalog.get_model_entry(request.model_id, provider_id)
        if not entry:
            return 0.0

        # Heuristic estimation: if we know input length, use it. Otherwise guess based on defaults.
        # In a real engine, we might tokenize the prompt here.
        messages = request.metadata.get("messages", [])
        prompt_chars = sum(len(str(m.get("content", ""))) for m in messages)
        estimated_prompt_tokens = max(1, prompt_chars // 4)
        
        # Assume 500 completion tokens on average for estimation
        estimated_completion_tokens = 500

        prompt_cost = (estimated_prompt_tokens / 1000.0) * entry.pricing.prompt_tokens_per_1k
        completion_cost = (estimated_completion_tokens / 1000.0) * entry.pricing.completion_tokens_per_1k
        
        return prompt_cost + completion_cost

    def filter_by_max_cost(self, request: RoutingRequest, providers: List[str], max_cost: float) -> List[str]:
        """
        Returns only providers whose estimated cost is <= max_cost.
        """
        affordable = []
        for pid in providers:
            cost = self.estimate_cost(request, pid)
            if cost <= max_cost:
                affordable.append(pid)
        return affordable
