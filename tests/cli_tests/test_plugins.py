"""
Tests for: llm-engine plugins list
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

PLUGINS_RESPONSE = [
    {"name": "rate-limiter", "version": "1.0.0", "enabled": True},
    {"name": "cache", "version": "2.1.0", "enabled": True},
    {"name": "audit-log", "version": "0.5.0", "enabled": False},
]


class TestPluginsList:
    def test_list_returns_plugins(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_get.return_value = MagicMock(plugins=MagicMock(list=MagicMock(return_value=PLUGINS_RESPONSE)))
            result = runner.invoke(app, ["plugins", "list"])
            assert result.exit_code == 0, result.output

    def test_list_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_get.return_value = MagicMock(plugins=MagicMock(list=MagicMock(return_value=PLUGINS_RESPONSE)))
            result = runner.invoke(app, ["plugins", "list", "--output", "json"])
            assert result.exit_code == 0, result.output
            assert "rate-limiter" in result.output

    def test_list_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_get.return_value = MagicMock(plugins=MagicMock(list=MagicMock(return_value=PLUGINS_RESPONSE)))
            result = runner.invoke(app, ["plugins", "list", "--output", "yaml"])
            assert result.exit_code == 0, result.output

    def test_list_table_output(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_get.return_value = MagicMock(plugins=MagicMock(list=MagicMock(return_value=PLUGINS_RESPONSE)))
            result = runner.invoke(app, ["plugins", "list", "--output", "table"])
            assert result.exit_code == 0, result.output

    def test_list_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.plugins.list.side_effect = Exception("503 Service Unavailable")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["plugins", "list"])
            assert result.exit_code != 0

    def test_list_empty(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_get.return_value = MagicMock(plugins=MagicMock(list=MagicMock(return_value=[])))
            result = runner.invoke(app, ["plugins", "list", "--output", "json"])
            assert result.exit_code == 0, result.output
