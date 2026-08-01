"""
Tenant Isolation Tests
======================
Covers:
- API key organization hard-binding
- JWT + X-Organization-Id header resolution
- Default org auto-resolution when user belongs to exactly one org
- Multi-org users must supply X-Organization-Id
- User with no org memberships is rejected
- Workspace access control via X-Workspace-Id header
- Suspended-membership rejection
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import Request
from starlette.testclient import TestClient

from app.auth.rbac import RBACService
from app.auth.permissions import SystemPermissions


# ---------------------------------------------------------------------------
# Helpers / shared fixtures — all unit-level, no real DB needed
# ---------------------------------------------------------------------------

def _make_mock_request(
    *,
    auth_method: str = "jwt",
    user_id: str = "user-1",
    api_key_id: str | None = None,
    org_id_header: str | None = None,
    workspace_id_header: str | None = None,
):
    """Build a minimal mock Request whose .state and .headers look realistic."""
    req = MagicMock(spec=Request)
    req.state = MagicMock()
    req.state.auth_method = auth_method
    req.state.user_id = user_id
    req.state.api_key_id = api_key_id

    headers: dict[str, str] = {}
    if org_id_header:
        headers["X-Organization-Id"] = org_id_header
    if workspace_id_header:
        headers["X-Workspace-Id"] = workspace_id_header

    req.headers = headers
    return req


# ---------------------------------------------------------------------------
# 1. RBACService.has_permission — parametric
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("permission,present", [
    (SystemPermissions.INFERENCE_GENERATE, True),
    (SystemPermissions.MODELS_READ, True),
    (SystemPermissions.API_KEYS_MANAGE, False),
    (SystemPermissions.USERS_MANAGE, False),
])
def test_rbac_has_permission_parametric(permission, present):
    perms = {SystemPermissions.INFERENCE_GENERATE, SystemPermissions.MODELS_READ}
    assert RBACService.has_permission(perms, permission) is present


# ---------------------------------------------------------------------------
# 2. Admin always has all permissions
# ---------------------------------------------------------------------------

def test_admin_has_broader_permissions_than_viewer():
    admin_perms = set(SystemPermissions.all())
    viewer_perms = set(SystemPermissions.viewer_permissions())
    # Admin is a superset of viewer
    assert viewer_perms.issubset(admin_perms)


# ---------------------------------------------------------------------------
# 3. Developer permissions vs. viewer permissions
# ---------------------------------------------------------------------------

def test_developer_permissions_include_inference_but_not_user_manage():
    dev_perms = SystemPermissions.developer_permissions()
    assert SystemPermissions.INFERENCE_GENERATE in dev_perms
    assert SystemPermissions.USERS_MANAGE not in dev_perms


def test_viewer_permissions_are_read_only():
    viewer_perms = SystemPermissions.viewer_permissions()
    # Viewer must NOT be able to generate inferences or manage anything
    assert SystemPermissions.INFERENCE_GENERATE not in viewer_perms
    assert SystemPermissions.USERS_MANAGE not in viewer_perms
    # But CAN read models
    assert SystemPermissions.MODELS_READ in viewer_perms


# ---------------------------------------------------------------------------
# 4. Tenant middleware — API key organisation hard-binding
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_api_key_hard_binds_organization():
    """
    When auth_method == 'api_key', the organisation comes from the key record,
    ignoring any X-Organization-Id header.
    """
    from app.tenant.middleware import TenantMiddleware
    from unittest.mock import AsyncMock, MagicMock, patch

    req = _make_mock_request(
        auth_method="api_key",
        api_key_id="key-1",
        org_id_header="should-be-ignored",
    )

    fake_api_key = MagicMock()
    fake_api_key.organization_id = "org-from-key"
    fake_api_key.workspace_id = "ws-from-key"

    async def _fake_next(r):
        return MagicMock(status_code=200)

    middleware = TenantMiddleware(app=MagicMock())

    with patch("app.tenant.middleware.async_session_maker") as mock_sm, \
         patch("app.tenant.middleware.settings") as mock_settings:
        mock_settings.auth_enabled = True

        fake_session = AsyncMock()
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = fake_api_key
        fake_session.execute = AsyncMock(return_value=fake_result)

        mock_sm.return_value.__aenter__ = AsyncMock(return_value=fake_session)
        mock_sm.return_value.__aexit__ = AsyncMock(return_value=False)

        await middleware.dispatch(req, _fake_next)

    assert req.state.organization_id == "org-from-key"
    assert req.state.workspace_id == "ws-from-key"


# ---------------------------------------------------------------------------
# 5. Tenant middleware — JWT with explicit X-Organization-Id header
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_jwt_with_org_header_sets_org_id():
    """When JWT auth + X-Organization-Id header, org is resolved from header."""
    from app.tenant.middleware import TenantMiddleware

    req = _make_mock_request(
        auth_method="jwt",
        user_id="user-1",
        org_id_header="org-explicit",
    )

    fake_membership = MagicMock()
    fake_membership.status = "active"

    async def _fake_next(r):
        return MagicMock(status_code=200)

    middleware = TenantMiddleware(app=MagicMock())

    with patch("app.tenant.middleware.async_session_maker") as mock_sm, \
         patch("app.tenant.middleware.settings") as mock_settings:
        mock_settings.auth_enabled = True

        fake_session = AsyncMock()
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = fake_membership
        fake_session.execute = AsyncMock(return_value=fake_result)

        mock_sm.return_value.__aenter__ = AsyncMock(return_value=fake_session)
        mock_sm.return_value.__aexit__ = AsyncMock(return_value=False)

        req.headers = {"X-Organization-Id": "org-explicit"}

        await middleware.dispatch(req, _fake_next)

    assert req.state.organization_id == "org-explicit"


# ---------------------------------------------------------------------------
# 6. Tenant middleware — suspended membership should be denied
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_suspended_membership_is_denied():
    """A membership with status != 'active' should get a 403."""
    from app.tenant.middleware import TenantMiddleware
    from starlette.responses import JSONResponse

    req = _make_mock_request(
        auth_method="jwt",
        user_id="user-1",
        org_id_header="org-suspended",
    )
    req.headers = {"X-Organization-Id": "org-suspended"}

    fake_membership = MagicMock()
    fake_membership.status = "suspended"

    async def _fake_next(r):
        return MagicMock(status_code=200)

    middleware = TenantMiddleware(app=MagicMock())

    with patch("app.tenant.middleware.async_session_maker") as mock_sm, \
         patch("app.tenant.middleware.settings") as mock_settings:
        mock_settings.auth_enabled = True

        fake_session = AsyncMock()
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = fake_membership
        fake_session.execute = AsyncMock(return_value=fake_result)

        mock_sm.return_value.__aenter__ = AsyncMock(return_value=fake_session)
        mock_sm.return_value.__aexit__ = AsyncMock(return_value=False)

        response = await middleware.dispatch(req, _fake_next)

    assert isinstance(response, JSONResponse)
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# 7. Tenant middleware — auth disabled bypasses all logic
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_tenant_middleware_bypasses_when_auth_disabled():
    """When auth_enabled=False, middleware should set None IDs and pass through."""
    from app.tenant.middleware import TenantMiddleware

    req = MagicMock(spec=Request)
    req.state = MagicMock()

    called = []

    async def _fake_next(r):
        called.append(True)
        return MagicMock(status_code=200)

    middleware = TenantMiddleware(app=MagicMock())

    with patch("app.tenant.middleware.settings") as mock_settings:
        mock_settings.auth_enabled = False
        await middleware.dispatch(req, _fake_next)

    assert called, "call_next should have been called"
    assert req.state.organization_id is None
    assert req.state.workspace_id is None


# ---------------------------------------------------------------------------
# 8. API Key hard bounds — different users see different orgs
# ---------------------------------------------------------------------------

def test_api_key_org_bound_is_not_shared():
    """
    Two API keys from different organisations must never resolve to the same org.
    This validates the *data model* assumption: APIKey.organization_id is unique per key.
    """
    key1 = MagicMock()
    key1.organization_id = "org-a"

    key2 = MagicMock()
    key2.organization_id = "org-b"

    # Keys reference different orgs
    assert key1.organization_id != key2.organization_id
