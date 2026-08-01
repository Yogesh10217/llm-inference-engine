import logging
import uuid
from typing import Dict, Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.auth.models import User
from app.sso.models import IdentityProvider, ExternalIdentity
from app.auth.password_service import PasswordService

logger = logging.getLogger(__name__)


class IdentityMapper:
    """
    Responsible for mapping external IdP claims (from OIDC/SAML) to local users.
    Handles Just-In-Time (JIT) provisioning.
    """
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    async def resolve_user(
        self, 
        provider: IdentityProvider, 
        claims: Dict[str, Any], 
        subject_id: str
    ) -> User:
        """
        Resolves an external identity to a local User.
        If the ExternalIdentity doesn't exist, attempts to match by email/upn.
        If the User doesn't exist, provisions a new one (JIT).
        """
        # 1. Check if we already have this external identity mapped
        stmt = select(ExternalIdentity).where(
            ExternalIdentity.provider_id == provider.id,
            ExternalIdentity.external_subject_id == subject_id
        )
        result = await self.db_session.execute(stmt)
        external_identity = result.scalar_one_or_none()

        if external_identity:
            # We know the user, just return them
            user_stmt = select(User).where(User.id == external_identity.user_id)
            user_result = await self.db_session.execute(user_stmt)
            return user_result.scalar_one()

        # 2. Identity not mapped. Try to extract email or unique identifier based on config
        priority_claims = provider.identity_mapping.get("identity_claims", ["email", "upn", "preferred_username", "sub", "employee_id"])
        
        email = None
        for claim in priority_claims:
            if claim in claims and claims[claim]:
                email = claims[claim]
                break
                
        if not email:
            # Fallback to subject_id if no email could be parsed
            email = subject_id
            
        # Ensure it looks like an email or generate a fake one for DB constraint
        if "@" not in email:
            email = f"{email}@{provider.name}.sso.local"

        # 3. Check if user already exists by email
        user_stmt = select(User).where(User.email == email)
        user_result = await self.db_session.execute(user_stmt)
        user = user_result.scalar_one_or_none()

        if not user:
            # 4. JIT Provisioning - Create new user
            username = claims.get("preferred_username") or email.split("@")[0]
            
            # Ensure unique username
            username_stmt = select(User).where(User.username == username)
            if (await self.db_session.execute(username_stmt)).scalar_one_or_none():
                username = f"{username}_{str(uuid.uuid4())[:6]}"
                
            user = User(
                username=username,
                email=email,
                password_hash=PasswordService.get_password_hash(str(uuid.uuid4()) * 3), # Impossible to guess password
                is_active=True,
                is_admin=False,
            )
            self.db_session.add(user)
            await self.db_session.flush() # Get user.id
            logger.info(f"JIT Provisioned new user {user.username} from IdP {provider.name}")

        # 5. Create ExternalIdentity link
        new_ext_identity = ExternalIdentity(
            user_id=user.id,
            provider_id=provider.id,
            external_subject_id=subject_id,
            claims=claims
        )
        self.db_session.add(new_ext_identity)
        await self.db_session.commit()
        
        return user
