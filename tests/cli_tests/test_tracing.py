"""
Tests for: llm-engine tracing status
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app

TRACING_RESPONSE = {
    "enabled": True,
    "backend": "jaeger",
    "sample_rate": 0.1,
    "spans_exported": 14523,
}


class TestTracingStatus:
    def test_status_returns_data(self, isolated_home, logged_in):
        with patch("cli.commands.tracing.get_client") as mock_get:
            mock_get.return_value = MagicMock(tracing=MagicMock(status=MagicMock(return_value=TRACING_RESPONSE)))
            result = runner.invoke(app, ["tracing", "status"])
            assert result.exit_code == 0, result.output

    def test_status_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.tracing.get_client") as mock_get:
            mock_get.return_value = MagicMock(tracing=MagicMock(status=MagicMock(return_value=TRACING_RESPONSE)))
            result = runner.invoke(app, ["tracing", "status", "--output", "json"])
            assert result.exit_code == 0, result.output
            assert "jaeger" in result.output

    def test_status_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.tracing.get_client") as mock_get:
            mock_get.return_value = MagicMock(tracing=MagicMock(status=MagicMock(return_value=TRACING_RESPONSE)))
            result = runner.invoke(app, ["tracing", "status", "--output", "yaml"])
            assert result.exit_code == 0, result.output

    def test_status_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.tracing.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.tracing.status.side_effect = Exception("Tracing service unavailable")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["tracing", "status"])
            assert result.exit_code != 0
