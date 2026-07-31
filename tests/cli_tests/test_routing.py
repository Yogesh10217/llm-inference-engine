"""
Tests for: llm-engine routing config
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

ROUTING_RESPONSE = {
    "strategy": "round_robin",
    "providers": ["openai", "anthropic"],
    "fallback_enabled": True,
    "timeout_ms": 5000,
}


class TestRoutingConfig:
    def test_config_returns_data(self, isolated_home, logged_in):
        with patch("cli.commands.routing.get_client") as mock_get:
            mock_get.return_value = MagicMock(routing=MagicMock(get=MagicMock(return_value=ROUTING_RESPONSE)))
            result = runner.invoke(app, ["routing", "config"])
            assert result.exit_code == 0, result.output

    def test_config_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.routing.get_client") as mock_get:
            mock_get.return_value = MagicMock(routing=MagicMock(get=MagicMock(return_value=ROUTING_RESPONSE)))
            result = runner.invoke(app, ["routing", "config", "--output", "json"])
            assert result.exit_code == 0, result.output
            assert "round_robin" in result.output

    def test_config_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.routing.get_client") as mock_get:
            mock_get.return_value = MagicMock(routing=MagicMock(get=MagicMock(return_value=ROUTING_RESPONSE)))
            result = runner.invoke(app, ["routing", "config", "--output", "yaml"])
            assert result.exit_code == 0, result.output

    def test_config_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.routing.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.routing.get.side_effect = Exception("Not Found")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["routing", "config"])
            assert result.exit_code != 0
