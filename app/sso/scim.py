import logging
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import or_, and_, func

from app.auth.models import User, Role, RoleAssignment
from app.sso.models import IdentityProvider, ExternalIdentity
from app.auth.password_service import PasswordService

logger = logging.getLogger(__name__)

# Basic SCIM 2.0 Schemas
SCIM_USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"
SCIM_GROUP_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:Group"
SCIM_LIST_RESPONSE = "urn:ietf:params:scim:api:messages:2.0:ListResponse"


class SCIMService:
    """
    Implements SCIM 2.0 Server capabilities for User and Group provisioning.
    Supports GET (Pagination, Filter), POST, PUT, PATCH, and ETags.
    """
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    def _user_to_scim(self, user: User, external_id: Optional[str] = None) -> Dict[str, Any]:
        """Maps local User to SCIM 2.0 User representation."""
        # ETag based on updated_at
        etag = f'W/"{int(user.updated_at.timestamp())}"'
        
        return {
            "schemas": [SCIM_USER_SCHEMA],
            "id": user.id,
            "externalId": external_id or user.id,
            "userName": user.username,
            "name": {
                "formatted": user.username
            },
            "emails": [
                {
                    "value": user.email,
                    "primary": True
                }
            ],
            "active": user.is_active,
            "meta": {
                "resourceType": "User",
                "created": user.created_at.isoformat() + "Z",
                "lastModified": user.updated_at.isoformat() + "Z",
                "version": etag,
                "location": f"/v1/scim/Users/{user.id}"
            }
        }

    async def get_users(self, start_index: int = 1, count: int = 100, filter_query: Optional[str] = None) -> Dict[str, Any]:
        """
        Implements SCIM GET /Users with Pagination and basic Filtering (eq).
        """
        stmt = select(User)
        
        if filter_query:
            # Basic parsing of SCIM filter e.g., 'userName eq "test@example.com"'
            if " eq " in filter_query:
                attr, val = filter_query.split(" eq ", 1)
                val = val.strip('"\'')
                if attr == "userName":
                    stmt = stmt.where(User.username == val)
                elif attr == "emails[type eq \"work\"].value" or attr == "emails.value":
                    stmt = stmt.where(User.email == val)
                elif attr == "externalId":
                    # Requires join with ExternalIdentity
                    stmt = stmt.join(ExternalIdentity).where(ExternalIdentity.external_subject_id == val)

        # Pagination
        offset = max(0, start_index - 1)
        stmt_page = stmt.offset(offset).limit(count)
        
        result = await self.db_session.execute(stmt_page)
        users = result.scalars().all()
        
        # Count total using efficient SQL COUNT(*)
        count_stmt = select(func.count(User.id))
        if filter_query:
            if " eq " in filter_query:
                attr, val = filter_query.split(" eq ", 1)
                val = val.strip("\"'")
                if attr == "userName":
                    count_stmt = count_stmt.where(User.username == val)
                elif attr in ("emails[type eq \"work\"].value", "emails.value"):
                    count_stmt = count_stmt.where(User.email == val)
                elif attr == "externalId":
                    count_stmt = count_stmt.select_from(
                        User.__table__.join(ExternalIdentity.__table__)
                    ).where(ExternalIdentity.external_subject_id == val)
        count_result = await self.db_session.execute(count_stmt)
        total_results = count_result.scalar()

        resources = [self._user_to_scim(u) for u in users]
        
        return {
            "schemas": [SCIM_LIST_RESPONSE],
            "totalResults": total_results,
            "startIndex": start_index,
            "itemsPerPage": len(resources),
            "Resources": resources
        }

    async def create_user(self, provider: IdentityProvider, data: Dict[str, Any]) -> Dict[str, Any]:
        """Implements SCIM POST /Users"""
        username = data.get("userName")
        emails = data.get("emails", [])
        email = emails[0].get("value") if emails else f"{username}@scim.local"
        active = data.get("active", True)
        external_id = data.get("externalId")

        # Check existing
        stmt = select(User).where(or_(User.username == username, User.email == email))
        if (await self.db_session.execute(stmt)).scalar_one_or_none():
            raise ValueError(f"User with username or email already exists")

        new_user = User(
            username=username,
            email=email,
            password_hash=PasswordService.get_password_hash(str(uuid.uuid4()) * 3),
            is_active=active
        )
        self.db_session.add(new_user)
        await self.db_session.flush()

        if external_id:
            ext_id = ExternalIdentity(
                user_id=new_user.id,
                provider_id=provider.id,
                external_subject_id=external_id
            )
            self.db_session.add(ext_id)

        await self.db_session.commit()
        return self._user_to_scim(new_user, external_id)

    async def update_user(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Implements SCIM PUT /Users/{id}"""
        stmt = select(User).where(User.id == user_id)
        user = (await self.db_session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise KeyError(f"User {user_id} not found")

        user.username = data.get("userName", user.username)
        if "emails" in data and data["emails"]:
            user.email = data["emails"][0].get("value", user.email)
        user.is_active = data.get("active", user.is_active)
        
        await self.db_session.commit()
        return self._user_to_scim(user)

    async def patch_user(self, user_id: str, operations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Implements SCIM PATCH /Users/{id}"""
        stmt = select(User).where(User.id == user_id)
        user = (await self.db_session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise KeyError(f"User {user_id} not found")

        for op in operations:
            op_type = op.get("op", "").lower()
            path = op.get("path", "")
            value = op.get("value")

            if op_type == "replace":
                if path == "active":
                    user.is_active = value
                elif path == "userName":
                    user.username = value
                elif path == "emails" or "emails[" in path:
                    # Simplified email patch
                    if isinstance(value, list) and value:
                        user.email = value[0].get("value", user.email)
                    elif isinstance(value, str):
                        user.email = value
            elif op_type == "add" and not path:
                # Add complex value
                if isinstance(value, dict):
                    if "active" in value: user.is_active = value["active"]
                    if "userName" in value: user.username = value["userName"]

        await self.db_session.commit()
        return self._user_to_scim(user)

    async def delete_user(self, user_id: str) -> None:
        """Implements SCIM DELETE /Users/{id} - Hard or Soft Delete"""
        stmt = select(User).where(User.id == user_id)
        user = (await self.db_session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise KeyError(f"User {user_id} not found")

        # Soft delete (deactivate) as per standard enterprise practice, or full delete
        # Here we perform a full delete to respect SCIM semantics unless configured otherwise
        await self.db_session.delete(user)
        await self.db_session.commit()
        
    async def process_bulk(self, provider: IdentityProvider, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Implements SCIM /Bulk endpoint.
        """
        operations = data.get("Operations", [])
        results = []
        
        for op in operations:
            method = op.get("method", "").upper()
            path = op.get("path", "")
            bulk_id = op.get("bulkId")
            op_data = op.get("data", {})
            
            result_op = {"method": method, "bulkId": bulk_id}
            
            try:
                if method == "POST" and path == "/Users":
                    res = await self.create_user(provider, op_data)
                    result_op["status"] = "201"
                    result_op["location"] = res["meta"]["location"]
                elif method == "DELETE" and path.startswith("/Users/"):
                    user_id = path.split("/")[-1]
                    await self.delete_user(user_id)
                    result_op["status"] = "204"
                elif method == "PATCH" and path.startswith("/Users/"):
                    user_id = path.split("/")[-1]
                    res = await self.patch_user(user_id, op_data.get("Operations", []))
                    result_op["status"] = "200"
                    result_op["location"] = res["meta"]["location"]
                else:
                    result_op["status"] = "400"
                    result_op["response"] = {"detail": f"Unsupported bulk operation: {method} {path}"}
            except Exception as e:
                result_op["status"] = "500" if not isinstance(e, (KeyError, ValueError)) else "400"
                result_op["response"] = {"detail": str(e)}
                
            results.append(result_op)
            
        return {
            "schemas": ["urn:ietf:params:scim:api:messages:2.0:BulkResponse"],
            "Operations": results
        }
