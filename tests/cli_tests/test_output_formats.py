"""
Output format tests.

Verifies that --output json/yaml/table/markdown produces valid,
non-empty output across all commands that support it.
"""
import json
import pytest
import yaml
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

MODELS_DATA = [{"id": "gpt-4", "object": "model", "provider": "openai"}]
PROVIDERS_DATA = {"status": "healthy", "providers": {"openai": {"status": "up"}}}
PLUGINS_DATA = [{"name": "rate-limiter", "version": "1.0.0", "enabled": True}]
ROUTING_DATA = {"strategy": "round_robin", "fallback_enabled": True}
TRACING_DATA = {"enabled": True, "backend": "jaeger"}


def _models_client(data=MODELS_DATA):
    c = MagicMock()
    c.models.list.return_value = data
    return c


def _providers_client(data=PROVIDERS_DATA):
    c = MagicMock()
    c.providers.health.return_value = data
    return c


class TestJsonOutput:
    def test_models_json_is_valid(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client", return_value=_models_client()):
            result = runner.invoke(app, ["models", "list", "--output", "json"])
        assert result.exit_code == 0, result.output
        parsed = json.loads(result.output.strip())
        assert isinstance(parsed, list)
        assert parsed[0]["id"] == "gpt-4"

    def test_providers_json_is_valid(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client", return_value=_providers_client()):
            result = runner.invoke(app, ["providers", "health", "--output", "json"])
        assert result.exit_code == 0, result.output
        parsed = json.loads(result.output.strip())
        assert "status" in parsed

    def test_config_json_is_valid(self, isolated_home, logged_in):
        result = runner.invoke(app, ["config", "show", "--output", "json"])
        assert result.exit_code == 0, result.output
        parsed = json.loads(result.output.strip())
        assert "active_profile" in parsed

    def test_version_json_is_valid(self, isolated_home, logged_in):
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.side_effect = ConnectionError("offline")
        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["version", "show", "--output", "json"])
        assert result.exit_code == 0, result.output
        parsed = json.loads(result.output.strip())
        assert "cli_version" in parsed


class TestYamlOutput:
    def test_models_yaml_is_valid(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client", return_value=_models_client()):
            result = runner.invoke(app, ["models", "list", "--output", "yaml"])
        assert result.exit_code == 0, result.output
        parsed = yaml.safe_load(result.output)
        assert parsed is not None

    def test_providers_yaml_is_valid(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client", return_value=_providers_client()):
            result = runner.invoke(app, ["providers", "health", "--output", "yaml"])
        assert result.exit_code == 0, result.output
        parsed = yaml.safe_load(result.output)
        assert "status" in parsed

    def test_config_yaml_is_valid(self, isolated_home, logged_in):
        result = runner.invoke(app, ["config", "show", "--output", "yaml"])
        assert result.exit_code == 0, result.output
        parsed = yaml.safe_load(result.output)
        assert "active_profile" in parsed


class TestTableOutput:
    def test_models_table_renders(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client", return_value=_models_client()):
            result = runner.invoke(app, ["models", "list", "--output", "table"])
        assert result.exit_code == 0, result.output

    def test_plugins_table_renders(self, isolated_home, logged_in):
        c = MagicMock()
        c.plugins.list.return_value = PLUGINS_DATA
        with patch("cli.commands.plugins.get_client", return_value=c):
            result = runner.invoke(app, ["plugins", "list", "--output", "table"])
        assert result.exit_code == 0, result.output

    def test_profile_list_table_renders(self, isolated_home, logged_in):
        result = runner.invoke(app, ["config", "profile", "list", "--output", "table"])
        assert result.exit_code == 0, result.output


class TestMarkdownOutput:
    def test_models_markdown_renders(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client", return_value=_models_client()):
            result = runner.invoke(app, ["models", "list", "--output", "markdown"])
        assert result.exit_code == 0, result.output

    def test_providers_markdown_renders(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client", return_value=_providers_client()):
            result = runner.invoke(app, ["providers", "health", "--output", "markdown"])
        assert result.exit_code == 0, result.output
