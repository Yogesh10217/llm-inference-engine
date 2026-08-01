"""Tests for app.sso.identity_mapper — JIT Provisioning and External Identity linking."""
import pytest
import pytest_asyncio
from unittest.mock import patch

from app.sso.identity_mapper import IdentityMapper
from app.sso.models import IdentityProvider, ExternalIdentity
from app.auth.models import User
from sqlalchemy.future import select


@pytest.mark.asyncio
async def test_jit_provisioning_creates_user_and_link(db_session):
    """When no local user or external identity exists, JIT provisioning creates both."""
    provider = IdentityProvider(
        id="idp-1",
        name="test-oidc",
        provider_type="oidc",
        is_active=True,
        configuration={},
        identity_mapping={"identity_claims": ["email"]},
    )
    db_session.add(provider)
    await db_session.commit()

    mapper = IdentityMapper(db_session)

    claims = {"email": "jit@example.com", "preferred_username": "jit_user"}
    user = await mapper.resolve_user(provider, claims, "sub-12345")

    assert user is not None
    assert user.email == "jit@example.com"
    assert user.username == "jit_user"
    assert user.is_active is True

    # Verify link was created
    stmt = select(ExternalIdentity).where(ExternalIdentity.user_id == user.id)
    link = (await db_session.execute(stmt)).scalar_one_or_none()
    assert link is not None
    assert link.provider_id == provider.id
    assert link.external_subject_id == "sub-12345"


@pytest.mark.asyncio
async def test_existing_user_is_linked_without_duplication(db_session):
    """When a local user already exists by email, JIT should link — not duplicate."""
    provider = IdentityProvider(
        id="idp-2",
        name="test-saml",
        provider_type="saml",
        is_active=True,
        configuration={},
        identity_mapping={"identity_claims": ["email"]},
    )
    db_session.add(provider)

    user = User(
        id="existing-uid",
        username="existing_user",
        email="existing@example.com",
        password_hash="bcrypt_hash_placeholder",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    mapper = IdentityMapper(db_session)
    claims = {"email": "existing@example.com"}
    resolved = await mapper.resolve_user(provider, claims, "sub-999")

    assert resolved.id == user.id
    assert resolved.username == "existing_user"

    stmt = select(ExternalIdentity).where(ExternalIdentity.external_subject_id == "sub-999")
    link = (await db_session.execute(stmt)).scalar_one_or_none()
    assert link is not None
    assert link.user_id == user.id


@pytest.mark.asyncio
async def test_returning_user_via_external_identity(db_session):
    """Second login for an already-mapped external identity should return the same user."""
    provider = IdentityProvider(
        id="idp-3",
        name="returning-oidc",
        provider_type="oidc",
        is_active=True,
        configuration={},
        identity_mapping={"identity_claims": ["email"]},
    )
    db_session.add(provider)

    user = User(
        id="returning-uid",
        username="returner",
        email="returner@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    ext = ExternalIdentity(
        user_id=user.id,
        provider_id=provider.id,
        external_subject_id="sub-returning",
    )
    db_session.add(ext)
    await db_session.commit()

    mapper = IdentityMapper(db_session)
    resolved = await mapper.resolve_user(provider, {"email": "returner@example.com"}, "sub-returning")

    assert resolved.id == user.id
