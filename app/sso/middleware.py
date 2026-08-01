import logging
from typing import Optional
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.sso.session_manager import SessionManager
from app.sso.config import SSOConfig

logger = logging.getLogger(__name__)

class SSOMiddleware(BaseHTTPMiddleware):
    """
    Middleware that intercepts requests to resolve OIDC/SAML cookie-based sessions,
    and sets request.state.user and request.state.sso_session if a valid SSO session is found.
    This sits in the middleware stack *before* Tenant and RBAC, but *after* JWT (AuthenticationMiddleware).
    Wait, the user requested: API Key -> JWT -> SSO Session. 
    So if API Key or JWT already authenticated the user, we can skip or supplement.
    """
    def __init__(self, app, config: SSOConfig):
        super().__init__(app)
        self.config = config

    async def dispatch(self, request: Request, call_next):
        if not self.config.sso_enabled:
            return await call_next(request)

        # If user is already authenticated by API Key or JWT (they would set request.state.user),
        # we still check SSO session. If it's an API request, we probably don't have an SSO cookie.
        # But if we do have an SSO cookie, we use it.
        if hasattr(request.state, "user") and request.state.user is not None:
            # Already authenticated by a previous middleware (API Key or JWT)
            return await call_next(request)

        sso_cookie_name = self.config.sso_cookie_name
        session_id = request.cookies.get(sso_cookie_name)

        if session_id:
            async with async_session_maker() as db_session:
                session_manager = SessionManager(
                    db_session, 
                    absolute_timeout_minutes=self.config.sso_session_absolute_timeout_minutes,
                    idle_timeout_minutes=self.config.sso_session_idle_timeout_minutes
                )
                
                sso_session = await session_manager.get_valid_session(session_id)
                if sso_session:
                    # Fetch user
                    from sqlalchemy.future import select
                    from app.auth.models import User
                    user = (await db_session.execute(select(User).where(User.id == sso_session.user_id))).scalar_one_or_none()
                    if user:
                        request.state.user = user
                        request.state.sso_session = sso_session
                        request.state.auth_method = "sso"
                        
                        # In a complete implementation, we'd also pull in the IdP injected roles here 
                        # and attach them to request.state.roles so RBAC middleware can read them.

        response = await call_next(request)
        return response
