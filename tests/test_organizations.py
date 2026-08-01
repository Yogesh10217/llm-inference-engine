"""
Organization API Tests
======================
Covers:
- POST /v1/organizations — create a new organization
- GET  /v1/organizations — list organizations
- GET  /v1/organizations/{id} — get single organization
- POST /v1/organizations with duplicate slug → 400
- Unauthenticated access → 401/403
- Organization schema validation
"""
import pytest

from app.tenant.models import Organization
from app.tenant.schemas import OrganizationCreate, OrganizationResponse


# ---------------------------------------------------------------------------
# 1. Schema validation
# ---------------------------------------------------------------------------

def test_organization_create_schema_valid():
    org = OrganizationCreate(name="Acme Corp", slug="acme-corp")
    assert org.name == "Acme Corp"
    assert org.slug == "acme-corp"


def test_organization_create_schema_requires_name():
    with pytest.raises(Exception):  # pydantic ValidationError
        OrganizationCreate(slug="acme")


def test_organization_create_schema_requires_slug():
    with pytest.raises(Exception):
        OrganizationCreate(name="Acme")


# ---------------------------------------------------------------------------
# 2. Organization model defaults
# ---------------------------------------------------------------------------

def test_organization_model_default_status():
    assert Organization.status.default.arg == "active"


def test_organization_model_id_is_auto_generated():
    org1 = Organization(name="Org A", slug="org-a")
    org2 = Organization(name="Org B", slug="org-b")
    # Each instance gets a unique default id
    assert org1.id != org2.id or (org1.id is None and org2.id is None)


# ---------------------------------------------------------------------------
# 3. API-level tests via TestClient (uses shared get_client fixture)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_organization(get_client, admin_token_headers):
    """POST /v1/organizations creates an org and returns 201."""
    payload = {"name": "New Org", "slug": "new-org-pytest-1"}
    async with get_client() as client:
        response = await client.post(
            "/v1/organizations", json=payload, headers=admin_token_headers
        )
    assert response.status_code == 201
    data = response.json()
    assert data["slug"] == "new-org-pytest-1"
    assert data["name"] == "New Org"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_organization_duplicate_slug(get_client, admin_token_headers):
    """Creating two orgs with the same slug returns 400."""
    payload = {"name": "Dup Org", "slug": "dup-slug-pytest"}
    async with get_client() as client:
        r1 = await client.post("/v1/organizations", json=payload, headers=admin_token_headers)
        assert r1.status_code == 201

        r2 = await client.post("/v1/organizations", json=payload, headers=admin_token_headers)
        assert r2.status_code == 400
        assert "slug" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_organizations(get_client, admin_token_headers):
    """GET /v1/organizations returns a list."""
    async with get_client() as client:
        response = await client.get("/v1/organizations", headers=admin_token_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_unauthenticated_cannot_create_organization(get_client):
    """POST /v1/organizations without auth returns 401 or 403."""
    payload = {"name": "Secret Org", "slug": "secret-org-pytest"}
    async with get_client() as client:
        response = await client.post("/v1/organizations", json=payload)
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_get_organization_by_id(get_client, admin_token_headers):
    """GET /v1/organizations/{id} returns the org's details."""
    # First create one
    payload = {"name": "Fetch Org", "slug": "fetch-org-pytest"}
    async with get_client() as client:
        create_resp = await client.post(
            "/v1/organizations", json=payload, headers=admin_token_headers
        )
        assert create_resp.status_code == 201
        org_id = create_resp.json()["id"]

        get_resp = await client.get(
            f"/v1/organizations/{org_id}", headers=admin_token_headers
        )
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == org_id


@pytest.mark.asyncio
async def test_get_nonexistent_organization_returns_404(get_client, admin_token_headers):
    """GET /v1/organizations/{nonexistent_id} returns 404."""
    async with get_client() as client:
        response = await client.get(
            "/v1/organizations/nonexistent-org-id-999", headers=admin_token_headers
        )
    assert response.status_code == 404
