"""Tests for app.sso.role_mapper — Group-to-Role mapping with sync modes."""
import pytest

from app.sso.role_mapper import RoleMapper
from app.sso.models import IdentityProvider
from app.auth.models import User, Role, RoleAssignment
from sqlalchemy.future import select


@pytest.mark.asyncio
async def test_authoritative_sync_adds_and_removes_roles(db_session):
    """Authoritative sync mode should add mapped roles and revoke unmapped ones."""
    admin_role = Role(id="r-admin", name="admin", description="Admin role")
    editor_role = Role(id="r-editor", name="editor", description="Editor role")
    viewer_role = Role(id="r-viewer", name="viewer", description="Viewer role")
    db_session.add_all([admin_role, editor_role, viewer_role])

    user = User(
        id="rm-user-1",
        username="role_user",
        email="roles@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    # Pre-assign viewer role (should be revoked by authoritative sync)
    db_session.add(RoleAssignment(user_id=user.id, role_id=viewer_role.id))
    await db_session.commit()

    provider = IdentityProvider(
        id="idp-rm",
        name="test-sso",
        provider_type="oidc",
        is_active=True,
        configuration={},
        role_mapping={
            "groups_claim": "groups",
            "sync_mode": "authoritative",
            "mapping": {
                "idp_admin_group": ["admin"],
                "idp_editor_group": ["editor"],
            },
        },
    )

    mapper = RoleMapper(db_session)
    claims = {"groups": ["idp_admin_group"]}
    await mapper.sync_roles(user, provider, claims)

    stmt = select(RoleAssignment).where(RoleAssignment.user_id == user.id)
    assignments = (await db_session.execute(stmt)).scalars().all()
    role_ids = {a.role_id for a in assignments}

    assert admin_role.id in role_ids
    assert viewer_role.id not in role_ids  # removed by authoritative sync
    assert editor_role.id not in role_ids  # not in the groups claim


@pytest.mark.asyncio
async def test_append_sync_preserves_existing_roles(db_session):
    """Append sync mode should add mapped roles but never remove existing ones."""
    admin_role = Role(id="r-admin2", name="admin2", description="Admin")
    viewer_role = Role(id="r-viewer2", name="viewer2", description="Viewer")
    db_session.add_all([admin_role, viewer_role])

    user = User(
        id="rm-user-2",
        username="append_user",
        email="append@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    db_session.add(RoleAssignment(user_id=user.id, role_id=viewer_role.id))
    await db_session.commit()

    provider = IdentityProvider(
        id="idp-rm2",
        name="test-sso-append",
        provider_type="oidc",
        is_active=True,
        configuration={},
        role_mapping={
            "groups_claim": "groups",
            "sync_mode": "append",
            "mapping": {"idp_admin_group": ["admin2"]},
        },
    )

    mapper = RoleMapper(db_session)
    await mapper.sync_roles(user, provider, {"groups": ["idp_admin_group"]})

    stmt = select(RoleAssignment).where(RoleAssignment.user_id == user.id)
    all_assignments = (await db_session.execute(stmt)).scalars().all()
    role_ids = {a.role_id for a in all_assignments}

    assert admin_role.id in role_ids
    assert viewer_role.id in role_ids  # preserved
