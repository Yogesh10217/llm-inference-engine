from datetime import datetime, timezone
import uuid
from typing import Optional, Dict, Any

from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import mapped_column, Mapped, relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


class IdentityProvider(Base):
    __tablename__ = "sso_identity_providers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    provider_type: Mapped[str] = mapped_column(String, nullable=False)  # "oidc" or "saml"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    domain_hints: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # Comma separated domains

    # JSON configuration for dynamic flexibility (e.g., client_id, issuer, metadata_url)
    configuration: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    
    # Mapping configuration for identity and roles
    identity_mapping: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    role_mapping: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class ExternalIdentity(Base):
    __tablename__ = "sso_external_identities"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="CASCADE"), nullable=False, index=True)
    external_subject_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    
    # Store raw claims for debugging and syncing
    claims: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)

    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UserSession(Base):
    __tablename__ = "sso_user_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_id: Mapped[Optional[str]] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="SET NULL"), nullable=True)
    
    # The external session ID (from IdP) if we want to support SLO (Single Logout)
    external_session_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    
    ip_address: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class SAMLAssertion(Base):
    """Tracks processed SAML assertions to prevent replay attacks."""
    __tablename__ = "sso_saml_assertions"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # The Assertion ID
    provider_id: Mapped[str] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OIDCState(Base):
    """Tracks OIDC authorization flow state to prevent CSRF."""
    __tablename__ = "sso_oidc_states"

    state: Mapped[str] = mapped_column(String, primary_key=True)
    nonce: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    code_verifier: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="CASCADE"), nullable=False)
    return_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SCIMToken(Base):
    """Dedicated tokens for SCIM provisioning endpoints (different from inference API Keys)."""
    __tablename__ = "sso_scim_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    provider_id: Mapped[str] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    hashed_token: Mapped[str] = mapped_column(String, nullable=False)
    prefix: Mapped[str] = mapped_column(String, nullable=False, index=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SCIMProvisionJob(Base):
    """Tracks bulk SCIM operations or async provisioning tasks."""
    __tablename__ = "sso_scim_provision_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    provider_id: Mapped[str] = mapped_column(ForeignKey("sso_identity_providers.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String, default="pending")  # pending, completed, failed
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
