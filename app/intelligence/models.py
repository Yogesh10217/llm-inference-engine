import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, String, Float, Integer, JSON, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class RoutingHistory(Base):
    """
    Logs every routing decision for observability and cost analysis.
    Supports retention policies.
    """
    __tablename__ = "routing_history"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    
    # Request Context
    organization_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    workspace_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    
    # Routing Details
    model_id: Mapped[str] = mapped_column(String, index=True)
    provider_id: Mapped[str] = mapped_column(String, index=True)
    reason: Mapped[str] = mapped_column(String) # e.g., "policy_override", "ab_test", "adaptive_score"
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    request_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)


class ProviderFeedback(Base):
    """
    Stores human-in-the-loop feedback to feed the QualityEngine.
    """
    __tablename__ = "provider_feedback"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    
    provider_id: Mapped[str] = mapped_column(String, index=True)
    model_id: Mapped[str] = mapped_column(String, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    stars: Mapped[Optional[int]] = mapped_column(Integer, nullable=True) # 1-5
    thumbs_up: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    
    tags: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True) # e.g., ["too_slow", "hallucination"]
    reason: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    free_text: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class Experiment(Base):
    """
    Manages A/B testing configurations.
    """
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, unique=True)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # States: running, completed, inconclusive
    status: Mapped[str] = mapped_column(String, default="running")
    winner_provider_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # Traffic weights (e.g. {"openai": 50, "anthropic": 50})
    weights: Mapped[dict] = mapped_column(JSON)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class CanaryConfig(Base):
    """
    Manages Canary rollouts.
    """
    __tablename__ = "canary_configs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    target_provider_id: Mapped[str] = mapped_column(String, index=True)
    rollout_percentage: Mapped[int] = mapped_column(Integer) # 1 to 100
    
    # Auto-rollback triggers
    max_error_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_latency_increase: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_cost_increase: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_success_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
