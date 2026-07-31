"""
Cross-cutting error handling tests.

Covers:
  - Invalid API key (401)
  - Connection refused
  - Timeout
  - 404 Not Found
  - 500 Internal Server Error
  - Malformed / unexpected response shapes
  - Missing configuration
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app


class TestInvalidApiKey:
    def test_models_with_invalid_key(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = Exception("401 Unauthorized")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
        assert result.exit_code != 0
        assert "Error" in result.output or "Unauthorized" in result.output

    def test_chat_with_invalid_key(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = Exception("401 Unauthorized")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "create", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0

    def test_plugins_with_invalid_key(self, isolated_home, logged_in):
        with patch("cli.commands.plugins.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.plugins.list.side_effect = Exception("403 Forbidden")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["plugins", "list"])
        assert result.exit_code != 0


class TestConnectionRefused:
    def test_models_connection_refused(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = ConnectionError("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
        assert result.exit_code != 0

    def test_providers_connection_refused(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = ConnectionError("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["providers", "health"])
        assert result.exit_code != 0

    def test_routing_connection_refused(self, isolated_home, logged_in):
        with patch("cli.commands.routing.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.routing.get.side_effect = ConnectionError("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["routing", "config"])
        assert result.exit_code != 0


class TestTimeout:
    def test_models_timeout(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = TimeoutError("Request timed out")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
        assert result.exit_code != 0

    def test_chat_timeout(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = TimeoutError("Request timed out after 30s")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "create", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0


class TestHttpErrors:
    def test_404_not_found(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = Exception("404 Not Found")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
        assert result.exit_code != 0

    def test_500_server_error(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = Exception("500 Internal Server Error")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "create", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0

    def test_503_service_unavailable(self, isolated_home, logged_in):
        with patch("cli.commands.providers.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = Exception("503 Service Unavailable")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["providers", "health"])
        assert result.exit_code != 0


class TestMalformedResponses:
    def test_chat_empty_choices(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = {"choices": []}
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "create", "--model", "gpt-4", "--message", "Hi", "--output", "json"])
        assert result.exit_code == 0, result.output  # should render as-is

    def test_models_dict_instead_of_list(self, isolated_home, logged_in):
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.return_value = {"data": [], "object": "list"}
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list", "--output", "json"])
        assert result.exit_code == 0, result.output
