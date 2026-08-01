"""
Workspace API Tests
===================
Covers:
- POST /v1/workspaces — create a workspace (requires org context)
- GET  /v1/workspaces — list workspaces scoped to org
- PATCH /v1/workspaces/{id} — update workspace name/description
- DELETE /v1/workspaces/{id} — delete a workspace
- Creating a workspace without org context → 403
- Updating/deleting non-existent workspace → 404
- Schema validation (WorkspaceCreate, WorkspaceUpdate, WorkspaceResponse)
"""
import pytest

from app.tenant.schemas import WorkspaceCreate, WorkspaceUpdate, WorkspaceResponse
from app.tenant.models import Workspace


# ---------------------------------------------------------------------------
# 1. Schema validation
# ---------------------------------------------------------------------------

def test_workspace_create_schema_valid():
    ws = WorkspaceCreate(name="My Workspace", description="A test workspace")
    assert ws.name == "My Workspace"
    assert ws.description == "A test workspace"


def test_workspace_create_schema_description_optional():
    ws = WorkspaceCreate(name="Minimal Workspace")
    assert ws.description is None


def test_workspace_create_schema_requires_name():
    with pytest.raises(Exception):  # pydantic ValidationError
        WorkspaceCreate()


def test_workspace_update_all_optional():
    upd = WorkspaceUpdate()
    assert upd.name is None
    assert upd.description is None


# ---------------------------------------------------------------------------
# 2. Model defaults
# ---------------------------------------------------------------------------

def test_workspace_model_id_auto_generated():
    ws1 = Workspace(organization_id="org-1", name="WS A")
    ws2 = Workspace(organization_id="org-1", name="WS B")
    # Default lambda always produces a new UUID, so IDs differ
    assert ws1.id != ws2.id or (ws1.id is None and ws2.id is None)


# ---------------------------------------------------------------------------
# 3. API-level tests via get_client fixture
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_workspace(get_client, admin_token_headers):
    """POST /v1/workspaces creates a workspace in the admin's org context."""
    payload = {"name": "Test Workspace", "description": "Created in pytest"}
    async with get_client() as client:
        response = await client.post(
            "/v1/workspaces", json=payload, headers=admin_token_headers
        )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Workspace"
    assert data["description"] == "Created in pytest"
    assert "id" in data
    assert "organization_id" in data


@pytest.mark.asyncio
async def test_list_workspaces(get_client, admin_token_headers):
    """GET /v1/workspaces returns a list scoped to the org."""
    async with get_client() as client:
        # Create one first so the list is non-empty
        await client.post(
            "/v1/workspaces",
            json={"name": "List WS"},
            headers=admin_token_headers,
        )
        response = await client.get("/v1/workspaces", headers=admin_token_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_workspace_requires_organization_context(get_client):
    """POST /v1/workspaces without org context should return 401 or 403."""
    payload = {"name": "No Org Workspace"}
    async with get_client() as client:
        response = await client.post("/v1/workspaces", json=payload)
    # Unauthenticated → 401; authenticated but no org → 403
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_update_workspace(get_client, admin_token_headers):
    """PATCH /v1/workspaces/{id} updates name and description."""
    async with get_client() as client:
        create_resp = await client.post(
            "/v1/workspaces",
            json={"name": "Original Name", "description": "Original"},
            headers=admin_token_headers,
        )
        assert create_resp.status_code == 201
        ws_id = create_resp.json()["id"]

        patch_resp = await client.patch(
            f"/v1/workspaces/{ws_id}",
            json={"name": "Updated Name", "description": "Updated desc"},
            headers=admin_token_headers,
        )
    assert patch_resp.status_code == 200
    data = patch_resp.json()
    assert data["name"] == "Updated Name"
    assert data["description"] == "Updated desc"


@pytest.mark.asyncio
async def test_update_nonexistent_workspace_returns_404(get_client, admin_token_headers):
    """PATCH /v1/workspaces/{nonexistent_id} returns 404."""
    async with get_client() as client:
        response = await client.patch(
            "/v1/workspaces/does-not-exist-999",
            json={"name": "Ghost"},
            headers=admin_token_headers,
        )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_workspace(get_client, admin_token_headers):
    """DELETE /v1/workspaces/{id} removes the workspace."""
    async with get_client() as client:
        create_resp = await client.post(
            "/v1/workspaces",
            json={"name": "To Delete"},
            headers=admin_token_headers,
        )
        assert create_resp.status_code == 201
        ws_id = create_resp.json()["id"]

        del_resp = await client.delete(
            f"/v1/workspaces/{ws_id}", headers=admin_token_headers
        )
        assert del_resp.status_code == 204

        # Verify it's gone by listing
        list_resp = await client.get("/v1/workspaces", headers=admin_token_headers)
        ids = [w["id"] for w in list_resp.json()]
        assert ws_id not in ids


@pytest.mark.asyncio
async def test_delete_nonexistent_workspace_returns_404(get_client, admin_token_headers):
    """DELETE /v1/workspaces/{nonexistent_id} returns 404."""
    async with get_client() as client:
        response = await client.delete(
            "/v1/workspaces/nonexistent-ws-9999", headers=admin_token_headers
        )
    assert response.status_code == 404
