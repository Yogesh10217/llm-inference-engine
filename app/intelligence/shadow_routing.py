import asyncio
import logging
from typing import Any, Dict
from app.intelligence.metrics import shadow_requests_total
from app.intelligence.evaluation import EvaluationFramework

logger = logging.getLogger(__name__)

class ShadowRoutingEngine:
    """
    Duplicates requests to a secondary provider for comparison.
    Executes entirely in the background so it doesn't block the primary response.
    """
    
    @staticmethod
    async def shadow_request(
        primary_provider: str,
        shadow_provider: str,
        request_metadata: Dict[str, Any],
        primary_response_text: str,
        primary_latency_ms: float,
        execute_shadow_fn # async callback that executes the request on the shadow provider
    ):
        """
        Fire and forget the shadow request.
        """
        shadow_requests_total.labels(
            primary_provider=primary_provider, 
            shadow_provider=shadow_provider
        ).inc()
        
        asyncio.create_task(
            ShadowRoutingEngine._execute_and_compare(
                primary_provider, shadow_provider, request_metadata, 
                primary_response_text, primary_latency_ms, execute_shadow_fn
            )
        )

    @staticmethod
    async def _execute_and_compare(
        primary_provider: str,
        shadow_provider: str,
        request_metadata: Dict[str, Any],
        primary_response_text: str,
        primary_latency_ms: float,
        execute_shadow_fn
    ):
        try:
            start_time = asyncio.get_event_loop().time()
            shadow_response_text = await execute_shadow_fn(request_metadata)
            shadow_latency_ms = (asyncio.get_event_loop().time() - start_time) * 1000.0
            
            # Compare
            bleu = EvaluationFramework.calculate_bleu(primary_response_text, shadow_response_text)
            rouge = EvaluationFramework.calculate_rouge(primary_response_text, shadow_response_text)
            sim = EvaluationFramework.semantic_similarity(primary_response_text, shadow_response_text)
            
            primary_json_valid = EvaluationFramework.check_json_validity(primary_response_text)
            shadow_json_valid = EvaluationFramework.check_json_validity(shadow_response_text)
            
            logger.info(
                f"Shadow Comparison [{primary_provider} vs {shadow_provider}]: "
                f"Latencies: {primary_latency_ms:.1f}ms vs {shadow_latency_ms:.1f}ms. "
                f"Semantic Sim: {sim:.2f}, BLEU: {bleu:.2f}, ROUGE: {rouge:.2f}. "
                f"JSON Valid: {primary_json_valid} vs {shadow_json_valid}"
            )
            
            # In a real system, we would persist this to a shadow_comparisons table in SQLite
            
        except Exception as e:
            logger.error(f"Shadow routing execution failed: {str(e)}")
