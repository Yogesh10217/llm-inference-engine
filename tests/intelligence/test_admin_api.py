import pytest


@pytest.mark.asyncio
async def test_get_providers_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/providers returns the provider list."""
    client = get_client()
    response = await client.get("/v1/intelligence/providers", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_get_models_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/models returns the model catalog."""
    client = get_client()
    response = await client.get("/v1/intelligence/models", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], dict)


@pytest.mark.asyncio
async def test_get_provider_health_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/provider-health returns health states."""
    client = get_client()
    response = await client.get("/v1/intelligence/provider-health", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], dict)


@pytest.mark.asyncio
async def test_get_policies_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/policies returns the policy configuration."""
    client = get_client()
    response = await client.get("/v1/intelligence/policies", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "org_policies" in data["data"]


@pytest.mark.asyncio
async def test_get_provider_ranking_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/provider-ranking returns real ranking data
    computed from ProviderRanker, CostEngine, QualityEngine, AdaptiveOptimizer,
    and ProviderHealthTracker."""
    client = get_client()
    response = await client.get("/v1/intelligence/provider-ranking", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], dict)

    # If the catalog has entries, verify the response structure is fully populated
    if data["data"]:
        model_id = list(data["data"].keys())[0]
        rankings = data["data"][model_id]
        assert isinstance(rankings, list)
        if rankings:
            entry = rankings[0]
            # Core fields from ProviderRanker
            assert "provider_id" in entry
            assert "score" in entry
            assert isinstance(entry["score"], (int, float))
            assert 0.0 <= entry["score"] <= 100.0

            # CostEngine field
            assert "estimated_cost" in entry
            assert isinstance(entry["estimated_cost"], (int, float))
            assert entry["estimated_cost"] >= 0.0

            # ProviderHealthTracker field
            assert "health_state" in entry
            assert entry["health_state"] in ("healthy", "degraded", "unavailable", "maintenance")

            # QualityEngine field
            assert "quality_score" in entry
            assert isinstance(entry["quality_score"], (int, float))
            assert 0.0 <= entry["quality_score"] <= 100.0

            # AdaptiveOptimizer fields (may be None if no traffic recorded)
            assert "latency_ms" in entry
            assert "success_rate" in entry

            # Rankings must be sorted descending by score
            scores = [r["score"] for r in rankings]
            assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_get_experiments_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/experiments returns experiment list."""
    client = get_client()
    response = await client.get("/v1/intelligence/experiments", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_get_canary_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/canary returns canary configuration list."""
    client = get_client()
    response = await client.get("/v1/intelligence/canary", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_get_feedback_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/feedback returns feedback list."""
    client = get_client()
    response = await client.get("/v1/intelligence/feedback", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_get_history_api(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/history returns routing history."""
    client = get_client()
    response = await client.get("/v1/intelligence/history", headers=admin_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_metrics_endpoint_does_not_exist(get_client, admin_token_headers):
    """Verify GET /v1/intelligence/metrics has been removed and returns 404/405.
    Prometheus is the authoritative metrics source; this endpoint was intentionally
    removed to avoid placeholder data."""
    client = get_client()
    response = await client.get("/v1/intelligence/metrics", headers=admin_token_headers)
    # Expect 404 (Not Found) or 405 (Method Not Allowed) since the route was removed
    assert response.status_code in (404, 405)
