import logging
from typing import List, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.auth.models import Role, User, RoleAssignment
from app.sso.models import IdentityProvider

logger = logging.getLogger(__name__)


class RoleMapper:
    """
    Maps external IdP groups to local platform roles based on IdP configuration.
    """
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    async def sync_roles(self, user: User, provider: IdentityProvider, claims: Dict[str, Any]) -> None:
        """
        Reads groups from the claims and syncs them to local roles based on the provider's role_mapping.
        """
        role_mapping_config = provider.role_mapping
        if not role_mapping_config:
            # No mapping configured, do nothing
            return

        groups_claim = role_mapping_config.get("groups_claim", "groups")
        external_groups = claims.get(groups_claim, [])
        
        if isinstance(external_groups, str):
            external_groups = [external_groups]

        # Extract mapped local roles
        # Map looks like: {"group_id_from_idp": ["admin", "editor"], "another_group": ["viewer"]}
        target_role_names = set()
        group_map = role_mapping_config.get("mapping", {})
        
        for group in external_groups:
            if group in group_map:
                mapped_roles = group_map[group]
                if isinstance(mapped_roles, str):
                    target_role_names.add(mapped_roles)
                elif isinstance(mapped_roles, list):
                    target_role_names.update(mapped_roles)
                    
        # Also include default roles if any
        default_roles = role_mapping_config.get("default_roles", [])
        target_role_names.update(default_roles)

        if not target_role_names:
            return

        # Fetch local role objects
        stmt = select(Role).where(Role.name.in_(target_role_names))
        result = await self.db_session.execute(stmt)
        target_roles = result.scalars().all()

        if not target_roles:
            logger.warning(f"IdP mapped roles {target_role_names} not found in local DB.")
            return

        target_role_ids = {r.id for r in target_roles}

        # Fetch user's current roles
        stmt_current = select(RoleAssignment).where(RoleAssignment.user_id == user.id)
        current_result = await self.db_session.execute(stmt_current)
        current_assignments = current_result.scalars().all()
        
        current_role_ids = {ra.role_id for ra in current_assignments}

        # Determine what to add and what to remove
        # By default, SSO assumes authoritative group control if "sync_mode" == "authoritative"
        sync_mode = role_mapping_config.get("sync_mode", "append")
        
        roles_to_add = target_role_ids - current_role_ids
        
        if sync_mode == "authoritative":
            roles_to_remove = current_role_ids - target_role_ids
        else:
            roles_to_remove = set()

        # Execute changes
        for role_id in roles_to_add:
            self.db_session.add(RoleAssignment(user_id=user.id, role_id=role_id))
            
        for ra in current_assignments:
            if ra.role_id in roles_to_remove:
                await self.db_session.delete(ra)
                
        await self.db_session.commit()
        
        if roles_to_add or roles_to_remove:
            logger.info(f"Synced roles for user {user.username} from IdP {provider.name}. Added: {roles_to_add}, Removed: {roles_to_remove}")
