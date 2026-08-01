"""
Phase 4.5 CLI Tests — Unit + Integration tests for the llm-engine CLI.
Uses typer.testing.CliRunner and unittest.mock for unit tests.
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from cli.main import app

runner = CliRunner()


# ─── Unit Tests ───────────────────────────────────────────────────────────────

class TestAuthCommands:
    def test_login_creates_profile(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        config_dir = tmp_path / ".llm-engine"
        config_dir.mkdir()
        result = runner.invoke(app, [
            "auth", "login",
            "--profile", "test",
            "--base-url", "http://localhost:8000",
            "--api-key", "test-key-123",
        ])
        assert result.exit_code == 0

    def test_whoami_without_login(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, ["auth", "whoami"])
        assert result.exit_code != 0

    def test_logout(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, ["auth", "logout"])
        # Should not crash even if not logged in
        assert result.exit_code == 0 or "not found" in result.output.lower()


class TestVersionCommand:
    def test_version_show(self):
        with patch("httpx.Client") as mock_client_class:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"version": "1.0.0", "api_version": "v1"}
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client
            result = runner.invoke(app, ["version", "show", "--output", "json"])
        assert result.exit_code == 0


class TestConfigCommands:
    def test_config_show(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0

    def test_profile_list(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, ["config", "profile", "list"])
        assert result.exit_code == 0

    def test_profile_add_and_use(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, [
            "config", "profile", "add", "staging",
            "--url", "http://staging.example.com",
            "--api-key", "staging-key"
        ])
        assert result.exit_code == 0
        result2 = runner.invoke(app, ["config", "profile", "use", "staging"])
        assert result2.exit_code == 0

    def test_profile_remove(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        runner.invoke(app, ["config", "profile", "add", "temp", "--url", "http://temp.example.com"])
        result = runner.invoke(app, ["config", "profile", "remove", "temp"])
        assert result.exit_code == 0

    def test_cannot_remove_default(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        result = runner.invoke(app, ["config", "profile", "remove", "default"])
        assert result.exit_code != 0


class TestChatCommands:
    def test_chat_create(self):
        with patch("cli.commands.chat.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat.return_value = {
                "id": "chatcmpl-123",
                "choices": [{"message": {"content": "Hello!"}}]
            }
            mock_get_client.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "create",
                "--model", "gpt-4",
                "--message", "Hello",
                "--output", "json"
            ])
            assert result.exit_code == 0, result.output
            mock_client.chat.assert_called_once()

    def test_chat_stream(self):
        with patch("cli.commands.chat.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter([
                json.dumps({"choices": [{"delta": {"content": "Hello"}}]}),
                json.dumps({"choices": [{"delta": {"content": " World"}}]}),
            ])
            mock_get_client.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream",
                "--model", "gpt-4",
                "--message", "Hi"
            ])
            assert result.exit_code == 0, result.output


class TestModelsCommands:
    def test_models_list(self):
        with patch("cli.commands.models.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.models.list.return_value = [
                {"id": "gpt-4", "object": "model"},
                {"id": "claude-3", "object": "model"},
            ]
            mock_get_client.return_value = mock_client
            result = runner.invoke(app, ["models", "list", "--output", "json"])
            assert result.exit_code == 0, result.output


class TestProvidersCommands:
    def test_providers_health(self):
        with patch("cli.commands.providers.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.providers.health.return_value = {"status": "healthy"}
            mock_get_client.return_value = mock_client
            result = runner.invoke(app, ["providers", "health"])
            assert result.exit_code == 0, result.output


class TestPluginsCommands:
    def test_plugins_list(self):
        with patch("cli.commands.plugins.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.plugins.list.return_value = [{"name": "plugin-a"}]
            mock_get_client.return_value = mock_client
            result = runner.invoke(app, ["plugins", "list"])
            assert result.exit_code == 0, result.output


class TestDoctorCommand:
    def test_doctor_run_with_mocked_server(self):
        with patch("httpx.Client") as mock_client_class:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.raise_for_status = MagicMock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client
            result = runner.invoke(app, ["doctor", "run"])
        # Should pass or at least not crash
        assert result.exit_code == 0 or result.exit_code == 1  # may fail on auth check with no key


class TestSdkCommands:
    def test_sdk_info(self):
        result = runner.invoke(app, ["sdk", "info", "--output", "json"])
        assert result.exit_code == 0

    def test_sdk_openapi(self):
        with patch("httpx.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"openapi": "3.0.0", "info": {"title": "LLM Engine"}}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response
            result = runner.invoke(app, ["sdk", "openapi"])
            assert result.exit_code == 0


# ─── Integration Tests (require running gateway) ──────────────────────────────

@pytest.mark.integration
class TestIntegration:
    """
    Integration tests that run against a live FastAPI test server.
    Run with: pytest -m integration tests/test_phase_4_5_cli.py
    """
    @pytest.fixture(autouse=True)
    def setup_client(self):
        """Use FastAPI TestClient to simulate live server."""
        import sys
        import os
        sys.path.insert(0, os.path.abspath("."))
        try:
            from fastapi.testclient import TestClient
            from app.main import app as fastapi_app
            self.server = TestClient(fastapi_app)
            self.base_url = "http://testserver"
        except ImportError:
            pytest.skip("FastAPI app not importable")

    def test_integration_health(self):
        response = self.server.get("/v1/health")
        assert response.status_code == 200

    def test_integration_models(self):
        response = self.server.get("/v1/models")
        assert response.status_code in (200, 401, 403)
