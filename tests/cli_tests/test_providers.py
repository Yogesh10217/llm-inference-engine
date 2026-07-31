"""
Tests for: llm-engine providers health
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

PROVIDERS_HEALTH = {
    "status": "healthy",
    "providers": {
        "openai": {"status": "up", "latency_ms": 120},
        "anthropic": {"status": "up", "latency_ms": 95},
        "mistral": {"status": "degraded", "latency_ms": 450},
    }
}


class TestProvidersHealth:
    def test_health_returns_data(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_get.return_value = MagicMock(providers=MagicMock(health=MagicMock(return_value=PROVIDERS_HEALTH)))
            result = runner.invoke(app, ["providers", "health"])
            assert result.exit_code == 0, result.output

    def test_health_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_get.return_value = MagicMock(providers=MagicMock(health=MagicMock(return_value=PROVIDERS_HEALTH)))
            result = runner.invoke(app, ["providers", "health", "--output", "json"])
            assert result.exit_code == 0, result.output
            assert "healthy" in result.output

    def test_health_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_get.return_value = MagicMock(providers=MagicMock(health=MagicMock(return_value=PROVIDERS_HEALTH)))
            result = runner.invoke(app, ["providers", "health", "--output", "yaml"])
            assert result.exit_code == 0, result.output

    def test_health_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = Exception("Service Unavailable")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["providers", "health"])
            assert result.exit_code != 0

    def test_health_connection_refused(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = ConnectionError("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["providers", "health"])
            assert result.exit_code != 0

    def test_health_malformed_response(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_get.return_value = MagicMock(providers=MagicMock(health=MagicMock(return_value=None)))
            result = runner.invoke(app, ["providers", "health", "--output", "json"])
            assert result.exit_code == 0  # None serializes as null
