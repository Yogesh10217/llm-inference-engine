from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any

from app.core.database import get_db_session
from app.auth.dependencies import require_admin
from app.api.dependencies import get_container
from app.core.container import ServiceContainer
from app.intelligence.models import Experiment, CanaryConfig, ProviderFeedback
from app.routing.request_router import RoutingRequest
from app.intelligence.provider_score import ProviderScorePolicy
from app.intelligence.provider_health import ProviderState
from sqlalchemy import select

router = APIRouter(prefix="/v1/intelligence", tags=["Intelligence"])

@router.get("/providers")
async def list_providers(container: ServiceContainer = Depends(get_container), _=Depends(require_admin)):
    """List all known providers from the model catalog."""
    return {"status": "success", "data": container.model_catalog.get_all_providers()}

@router.get("/models")
async def list_models(container: ServiceContainer = Depends(get_container), _=Depends(require_admin)):
    """List all models in the catalog and their lifecycles."""
    # Convert ModelEntry dataclass objects to dict for serialization
    data = {}
    for model_id, entries in container.model_catalog.get_all_models().items():
        data[model_id] = [e.__dict__ for e in entries]
    return {"status": "success", "data": data}

@router.get("/provider-health")
async def get_provider_health(container: ServiceContainer = Depends(get_container), _=Depends(require_admin)):
    """Get the robust health states of all providers."""
    states = container.provider_health.get_all_states()
    data = {k: {"state": v.state.value, "last_updated": v.last_updated.isoformat(), "error_message": v.error_message} for k, v in states.items()}
    return {"status": "success", "data": data}

@router.get("/provider-ranking")
async def get_provider_ranking(container: ServiceContainer = Depends(get_container), _=Depends(require_admin)):
    """Get current dynamic provider rankings computed from live intelligence data.

    For each model in the catalog, returns all available providers ranked by
    their composite score. The score is calculated using the existing
    ProviderRanker which aggregates data from: QualityEngine (feedback-driven
    quality scores), AdaptiveOptimizer (EMA latency and success rates),
    ProviderHealthTracker (health state), and CostEngine (estimated cost).
    """
    policy = ProviderScorePolicy()
    rankings = {}

    for model_id, entries in container.model_catalog.get_all_models().items():
        request = RoutingRequest(model_id=model_id, metadata={})
        model_rankings = []

        for entry in entries:
            pid = entry.provider_id

            # Cost estimation from CostEngine
            est_cost = container.cost_engine.estimate_cost(request, pid)

            # Composite score from ProviderRanker (uses QualityEngine,
            # AdaptiveOptimizer, and ProviderHealthTracker internally)
            score = container.provider_ranker.calculate_score(pid, est_cost, policy)

            # Health state from ProviderHealthTracker
            health_state = container.provider_health.get_state(pid)

            # Quality score from QualityEngine
            quality_score = container.quality_engine.get_score(pid)

            # Latency and success metrics from AdaptiveOptimizer
            opt_metrics = container.adaptive_optimizer.get_metrics(pid, "1m")
            latency_ms = opt_metrics.latency if opt_metrics else None
            success_rate = opt_metrics.success_rate if opt_metrics else None

            model_rankings.append({
                "provider_id": pid,
                "score": round(score, 2),
                "estimated_cost": round(est_cost, 6),
                "health_state": health_state.value,
                "quality_score": round(quality_score, 2),
                "latency_ms": round(latency_ms, 2) if latency_ms is not None else None,
                "success_rate": round(success_rate, 2) if success_rate is not None else None,
            })

        # Sort by score descending
        model_rankings.sort(key=lambda x: x["score"], reverse=True)
        rankings[model_id] = model_rankings

    return {"status": "success", "data": rankings}

@router.get("/experiments")
async def list_experiments(db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    result = await db.execute(select(Experiment))
    return {"status": "success", "data": result.scalars().all()}

@router.post("/experiments")
async def create_experiment(exp_data: Dict[str, Any], db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    exp = Experiment(**exp_data)
    db.add(exp)
    await db.commit()
    return {"status": "success", "data": exp}

@router.patch("/experiments/{exp_id}")
async def update_experiment(exp_id: str, updates: Dict[str, Any], db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    result = await db.execute(select(Experiment).where(Experiment.id == exp_id))
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    for k, v in updates.items():
        setattr(exp, k, v)
    await db.commit()
    return {"status": "success", "data": exp}

@router.get("/canary")
async def list_canaries(db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    result = await db.execute(select(CanaryConfig))
    return {"status": "success", "data": result.scalars().all()}

@router.patch("/canary")
async def update_canary(canary_id: str, updates: Dict[str, Any], db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    result = await db.execute(select(CanaryConfig).where(CanaryConfig.id == canary_id))
    canary = result.scalar_one_or_none()
    if not canary:
        raise HTTPException(status_code=404, detail="Canary not found")
    for k, v in updates.items():
        setattr(canary, k, v)
    await db.commit()
    return {"status": "success", "data": canary}

@router.get("/feedback")
async def get_feedback(db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    result = await db.execute(select(ProviderFeedback).order_by(ProviderFeedback.timestamp.desc()).limit(100))
    return {"status": "success", "data": result.scalars().all()}

@router.post("/feedback")
async def submit_feedback(feedback_data: Dict[str, Any], db: AsyncSession = Depends(get_db_session)):
    fb = ProviderFeedback(**feedback_data)
    db.add(fb)
    await db.commit()
    return {"status": "success"}

@router.get("/history")
async def get_routing_history(container: ServiceContainer = Depends(get_container), db: AsyncSession = Depends(get_db_session), _=Depends(require_admin)):
    """Fetch recent routing decision history."""
    history = await container.routing_history.get_history(db, limit=100)
    return {"status": "success", "data": history}


@router.get("/policies")
async def get_policies(container: ServiceContainer = Depends(get_container), _=Depends(require_admin)):
    """List current routing policies and their priorities."""
    return {"status": "success", "data": container.policy_engine.get_all_policies()}
