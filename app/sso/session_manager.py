from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.auth.models import User
from app.sso.models import UserSession, IdentityProvider


class SessionManager:
    """
    Manages stateful database sessions for SSO logins.
    """
    def __init__(self, db_session: AsyncSession, absolute_timeout_minutes: int = 720, idle_timeout_minutes: int = 60):
        self.db_session = db_session
        self.absolute_timeout_minutes = absolute_timeout_minutes
        self.idle_timeout_minutes = idle_timeout_minutes

    def _now(self):
        return datetime.now(timezone.utc)

    async def create_session(self, user: User, provider: IdentityProvider, external_session_id: Optional[str] = None, ip_address: Optional[str] = None, user_agent: Optional[str] = None) -> UserSession:
        expires_at = self._now() + timedelta(minutes=self.absolute_timeout_minutes)
        
        session = UserSession(
            user_id=user.id,
            provider_id=provider.id,
            external_session_id=external_session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at
        )
        self.db_session.add(session)
        await self.db_session.commit()
        return session

    async def get_valid_session(self, session_id: str) -> Optional[UserSession]:
        stmt = select(UserSession).where(UserSession.id == session_id, UserSession.is_revoked == False)
        result = await self.db_session.execute(stmt)
        session = result.scalar_one_or_none()
        
        if not session:
            return None
            
        now = self._now()
        
        # Check absolute timeout
        if now > session.expires_at:
            session.is_revoked = True
            await self.db_session.commit()
            return None
            
        # Check idle timeout
        idle_time = now - session.last_activity_at
        if idle_time > timedelta(minutes=self.idle_timeout_minutes):
            session.is_revoked = True
            await self.db_session.commit()
            return None
            
        # Sliding window update (throttle DB writes by only updating if > 5 minutes passed)
        if idle_time > timedelta(minutes=5):
            session.last_activity_at = now
            await self.db_session.commit()
            
        return session

    async def revoke_session(self, session_id: str) -> bool:
        stmt = select(UserSession).where(UserSession.id == session_id)
        result = await self.db_session.execute(stmt)
        session = result.scalar_one_or_none()
        if session:
            session.is_revoked = True
            await self.db_session.commit()
            return True
        return False
        
    async def revoke_all_user_sessions(self, user_id: str) -> None:
        stmt = select(UserSession).where(UserSession.user_id == user_id, UserSession.is_revoked == False)
        result = await self.db_session.execute(stmt)
        for session in result.scalars().all():
            session.is_revoked = True
        await self.db_session.commit()
