"""Tests for app.sso.scim — SCIM 2.0 CRUD, PATCH, Bulk, and pagination."""
import pytest

from app.sso.scim import SCIMService
from app.sso.models import IdentityProvider
from app.auth.models import User
from sqlalchemy.future import select


@pytest.mark.asyncio
async def test_create_user(db_session):
    """SCIM POST /Users should create a user and return SCIM representation."""
    provider = IdentityProvider(
        id="idp-scim-1",
        name="test-scim",
        provider_type="oidc",
        is_active=True,
        configuration={},
    )
    db_session.add(provider)
    await db_session.commit()

    scim = SCIMService(db_session)
    data = {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "userName": "scim_test_user",
        "externalId": "ext-123",
        "active": True,
        "emails": [{"value": "scim_test@example.com", "primary": True}],
    }
    result = await scim.create_user(provider, data)

    assert result["userName"] == "scim_test_user"
    assert result["active"] is True
    assert result["emails"][0]["value"] == "scim_test@example.com"

    stmt = select(User).where(User.username == "scim_test_user")
    user = (await db_session.execute(stmt)).scalar_one_or_none()
    assert user is not None
    assert user.email == "scim_test@example.com"


@pytest.mark.asyncio
async def test_patch_user_deactivate(db_session):
    """SCIM PATCH /Users should apply partial updates."""
    user = User(
        id="scim-patch-uid",
        username="patch_user",
        email="patch@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    scim = SCIMService(db_session)
    operations = [
        {"op": "replace", "path": "active", "value": False},
        {"op": "replace", "path": "userName", "value": "patched_user"},
    ]
    result = await scim.patch_user(user.id, operations)

    assert result["active"] is False
    assert result["userName"] == "patched_user"

    await db_session.refresh(user)
    assert user.is_active is False
    assert user.username == "patched_user"


@pytest.mark.asyncio
async def test_get_users_pagination_uses_count(db_session):
    """SCIM GET /Users should report correct totalResults using COUNT(*)."""
    for i in range(5):
        db_session.add(
            User(
                id=f"scim-page-{i}",
                username=f"page_user_{i}",
                email=f"page{i}@example.com",
                password_hash="hash",
                is_active=True,
            )
        )
    await db_session.commit()

    scim = SCIMService(db_session)
    result = await scim.get_users(start_index=1, count=2)

    assert result["totalResults"] == 5
    assert result["itemsPerPage"] == 2
    assert len(result["Resources"]) == 2


@pytest.mark.asyncio
async def test_delete_user(db_session):
    """SCIM DELETE /Users should remove the user."""
    user = User(
        id="scim-del-uid",
        username="del_user",
        email="del@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    scim = SCIMService(db_session)
    await scim.delete_user(user.id)

    stmt = select(User).where(User.id == user.id)
    assert (await db_session.execute(stmt)).scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_bulk_operations(db_session):
    """SCIM POST /Bulk should process multiple operations."""
    provider = IdentityProvider(
        id="idp-scim-bulk",
        name="bulk-scim",
        provider_type="oidc",
        is_active=True,
        configuration={},
    )
    db_session.add(provider)
    await db_session.commit()

    scim = SCIMService(db_session)
    bulk_data = {
        "Operations": [
            {
                "method": "POST",
                "path": "/Users",
                "bulkId": "b1",
                "data": {
                    "userName": "bulk_user_1",
                    "emails": [{"value": "bulk1@example.com", "primary": True}],
                },
            },
            {
                "method": "POST",
                "path": "/Users",
                "bulkId": "b2",
                "data": {
                    "userName": "bulk_user_2",
                    "emails": [{"value": "bulk2@example.com", "primary": True}],
                },
            },
        ]
    }
    result = await scim.process_bulk(provider, bulk_data)
    ops = result["Operations"]

    assert len(ops) == 2
    assert ops[0]["status"] == "201"
    assert ops[1]["status"] == "201"
