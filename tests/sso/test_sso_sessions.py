"""Tests for app.sso.session_manager — Session lifecycle, timeout, sliding window."""
import pytest
from datetime import datetime, timedelta, timezone

from app.sso.session_manager import SessionManager
from app.sso.models import IdentityProvider, UserSession
from app.auth.models import User
from sqlalchemy.future import select

import pytest_asyncio

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now():
    return datetime.now(timezone.utc)

@pytest_asyncio.fixture
async def setup_data(db_session):
    provider = IdentityProvider(
        id="idp-sess-1",
        name="test-sso",
        provider_type="oidc",
        is_active=True,
    )
    user = User(
        id="sess-user-1",
        username="sess_user",
        email="sess@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add_all([provider, user])
    await db_session.commit()
    return user, provider

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestSessionManager:

    @pytest.mark.asyncio
    async def test_create_session(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session, absolute_timeout_minutes=720, idle_timeout_minutes=60)
        
        session = await manager.create_session(user, provider, external_session_id="ext-123", ip_address="127.0.0.1")
        
        assert session is not None
        assert session.user_id == user.id
        assert session.provider_id == provider.id
        assert session.external_session_id == "ext-123"
        assert session.ip_address == "127.0.0.1"
        assert session.is_revoked is False
        assert session.expires_at > _now()

    @pytest.mark.asyncio
    async def test_get_valid_session_updates_last_activity(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session, absolute_timeout_minutes=720, idle_timeout_minutes=60)
        
        session = await manager.create_session(user, provider)
        
        # Manually backdate last_activity_at by 10 minutes to trigger sliding window update
        # Sliding window threshold is > 5 minutes
        past_time = _now() - timedelta(minutes=10)
        session.last_activity_at = past_time
        await db_session.commit()
        
        valid_session = await manager.get_valid_session(session.id)
        
        assert valid_session is not None
        assert valid_session.id == session.id
        assert valid_session.last_activity_at > past_time # It got updated to current time

    @pytest.mark.asyncio
    async def test_get_valid_session_rejects_idle_timeout(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session, absolute_timeout_minutes=720, idle_timeout_minutes=60)
        
        session = await manager.create_session(user, provider)
        
        # Backdate beyond idle timeout
        past_time = _now() - timedelta(minutes=61)
        session.last_activity_at = past_time
        await db_session.commit()
        
        valid_session = await manager.get_valid_session(session.id)
        
        assert valid_session is None
        
        # Verify it was marked as revoked in DB
        await db_session.refresh(session)
        assert session.is_revoked is True

    @pytest.mark.asyncio
    async def test_get_valid_session_rejects_absolute_timeout(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session, absolute_timeout_minutes=720, idle_timeout_minutes=60)
        
        session = await manager.create_session(user, provider)
        
        # Backdate expires_at to be in the past
        past_time = _now() - timedelta(minutes=1)
        session.expires_at = past_time
        await db_session.commit()
        
        valid_session = await manager.get_valid_session(session.id)
        
        assert valid_session is None
        
        # Verify it was marked as revoked in DB
        await db_session.refresh(session)
        assert session.is_revoked is True

    @pytest.mark.asyncio
    async def test_revoke_session(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session)
        
        session = await manager.create_session(user, provider)
        
        revoked = await manager.revoke_session(session.id)
        assert revoked is True
        
        await db_session.refresh(session)
        assert session.is_revoked is True
        
        # Getting a revoked session should return None
        valid_session = await manager.get_valid_session(session.id)
        assert valid_session is None

    @pytest.mark.asyncio
    async def test_revoke_all_user_sessions(self, db_session, setup_data):
        user, provider = setup_data
        manager = SessionManager(db_session)
        
        session1 = await manager.create_session(user, provider)
        session2 = await manager.create_session(user, provider)
        
        await manager.revoke_all_user_sessions(user.id)
        
        await db_session.refresh(session1)
        await db_session.refresh(session2)
        
        assert session1.is_revoked is True
        assert session2.is_revoked is True
