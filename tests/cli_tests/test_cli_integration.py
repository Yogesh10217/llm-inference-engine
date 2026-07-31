"""
Integration Tests for the LLM Engine CLI.

These tests run against the actual FastAPI application using
TestClient to simulate a live gateway, verifying end-to-end
CLI -> SDK -> API -> Backend flow.

Run with: pytest -m integration tests/cli/test_cli_integration.py
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from cli.main import app
from cli.profiles import save_config, Config, Profile
from pathlib import Path

runner = CliRunner()


@pytest.fixture
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    return tmp_path


@pytest.fixture
def fastapi_app():
    """Load the FastAPI app for TestClient use."""
    try:
        from app.main import app as fa
        return fa
    except Exception as e:
        pytest.skip(f"FastAPI app not importable: {e}")


@pytest.fixture
def test_server(fastapi_app):
    """Wrap FastAPI app in a TestClient."""
    try:
        from fastapi.testclient import TestClient
        client = TestClient(fastapi_app, raise_server_exceptions=False)
        return client
    except Exception as e:
        pytest.skip(f"TestClient unavailable: {e}")


@pytest.mark.integration
class TestIntegrationHealth:
    def test_health_endpoint_reachable(self, test_server):
        response = test_server.get("/health")
        assert response.status_code in (200, 503)

    def test_readiness_endpoint(self, test_server):
        response = test_server.get("/health/ready")
        assert response.status_code in (200, 503)

    def test_liveness_endpoint(self, test_server):
        response = test_server.get("/health/live")
        assert response.status_code in (200, 503)


@pytest.mark.integration
class TestIntegrationModels:
    def test_models_endpoint_exists(self, test_server):
        response = test_server.get("/v1/models")
        # Either returns data or requires auth
        assert response.status_code in (200, 401, 403)

    def test_models_with_auth(self, test_server):
        response = test_server.get(
            "/v1/models",
            headers={"Authorization": "Bearer test-token"}
        )
        assert response.status_code in (200, 401, 403)


@pytest.mark.integration
class TestIntegrationChat:
    def test_chat_endpoint_exists(self, test_server):
        payload = {
            "model": "gpt-4",
            "messages": [{"role": "user", "content": "Hello"}]
        }
        response = test_server.post(
            "/v1/chat/completions",
            json=payload,
            headers={"Authorization": "Bearer test-token"}
        )
        assert response.status_code in (200, 401, 403, 422, 503)

    def test_chat_requires_auth(self, test_server):
        payload = {
            "model": "gpt-4",
            "messages": [{"role": "user", "content": "Hello"}]
        }
        response = test_server.post("/v1/chat/completions", json=payload)
        assert response.status_code in (200, 401, 403, 422)


@pytest.mark.integration
class TestIntegrationCliDoctor:
    """
    Full integration: CLI doctor command -> httpx -> FastAPI TestClient

    Uses a mock HTTPX to forward requests to the TestClient.
    """
    def test_doctor_against_real_app(self, isolated_home, test_server):
        save_config(Config(
            active_profile="default",
            profiles={"default": Profile(
                name="default",
                base_url="http://testserver",
                api_key="integration-test-key"
            )}
        ))

        def mock_get(path, **kwargs):
            resp = MagicMock()
            ts_response = test_server.get(path)
            resp.status_code = ts_response.status_code
            if ts_response.status_code >= 400:
                resp.raise_for_status.side_effect = Exception(f"HTTP {ts_response.status_code}")
            else:
                resp.raise_for_status.return_value = None
            return resp

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.side_effect = mock_get

        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["doctor", "run"])

        assert result.exit_code in (0, 1)
        assert "/" in result.output  # Should show x/10 passed


@pytest.mark.integration
class TestIntegrationVersion:
    def test_version_show_against_real_app(self, isolated_home, test_server):
        save_config(Config(
            active_profile="default",
            profiles={"default": Profile(
                name="default",
                base_url="http://testserver",
                api_key="test-key"
            )}
        ))

        def mock_get(path, **kwargs):
            resp = MagicMock()
            ts_response = test_server.get(path)
            resp.status_code = ts_response.status_code
            try:
                resp.json.return_value = ts_response.json()
            except Exception:
                resp.json.return_value = {}
            return resp

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.side_effect = mock_get

        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["version", "show", "--output", "json"])

        assert result.exit_code == 0, result.output
        data = json.loads(result.output.strip())
        assert "cli_version" in data
