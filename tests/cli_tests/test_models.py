"""
Tests for: llm-engine models list
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

MODELS_RESPONSE = [
    {"id": "gpt-4", "object": "model", "provider": "openai"},
    {"id": "claude-3", "object": "model", "provider": "anthropic"},
    {"id": "mistral-7b", "object": "model", "provider": "mistral"},
]


class TestModelsList:
    def test_list_returns_models(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_get.return_value = MagicMock(models=MagicMock(list=MagicMock(return_value=MODELS_RESPONSE)))
            result = runner.invoke(app, ["models", "list"])
            assert result.exit_code == 0, result.output

    def test_list_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_get.return_value = MagicMock(models=MagicMock(list=MagicMock(return_value=MODELS_RESPONSE)))
            result = runner.invoke(app, ["models", "list", "--output", "json"])
            assert result.exit_code == 0, result.output
            assert "gpt-4" in result.output

    def test_list_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_get.return_value = MagicMock(models=MagicMock(list=MagicMock(return_value=MODELS_RESPONSE)))
            result = runner.invoke(app, ["models", "list", "--output", "yaml"])
            assert result.exit_code == 0, result.output
            assert "gpt-4" in result.output

    def test_list_table_output(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_get.return_value = MagicMock(models=MagicMock(list=MagicMock(return_value=MODELS_RESPONSE)))
            result = runner.invoke(app, ["models", "list", "--output", "table"])
            assert result.exit_code == 0, result.output

    def test_list_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = Exception("404 Not Found")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
            assert result.exit_code != 0

    def test_list_empty_response(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_get.return_value = MagicMock(models=MagicMock(list=MagicMock(return_value=[])))
            result = runner.invoke(app, ["models", "list", "--output", "json"])
            assert result.exit_code == 0, result.output

    def test_list_timeout(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = TimeoutError("Request timed out")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
            assert result.exit_code != 0
