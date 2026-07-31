"""
Tests for: llm-engine version show
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app


def _mock_httpx(version="1.2.3", api_version="v1", fail=False):
    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)

    if fail:
        mock_client.get.side_effect = ConnectionError("Connection refused")
    else:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"version": version, "api_version": api_version}
        mock_client.get.return_value = mock_resp

    return mock_client


class TestVersionShow:
    def test_version_shows_cli_version(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show"])
        assert result.exit_code == 0, result.output
        assert "0.1.0" in result.output  # cli_version

    def test_version_shows_gateway_version(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx(version="2.5.1")):
            result = runner.invoke(app, ["version", "show"])
        assert result.exit_code == 0, result.output
        assert "2.5.1" in result.output

    def test_version_json_output(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show", "--output", "json"])
        assert result.exit_code == 0, result.output
        assert "cli_version" in result.output
        assert "sdk_version" in result.output

    def test_version_yaml_output(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show", "--output", "yaml"])
        assert result.exit_code == 0, result.output

    def test_version_table_output(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show", "--output", "table"])
        assert result.exit_code == 0, result.output

    def test_version_gateway_unavailable_gracefully(self, isolated_home, logged_in):
        """When gateway is offline, version should still show CLI/SDK versions."""
        with patch("httpx.Client", return_value=_mock_httpx(fail=True)):
            result = runner.invoke(app, ["version", "show"])
        assert result.exit_code == 0, result.output
        assert "unavailable" in result.output or "0.1.0" in result.output

    def test_version_shows_profile_name(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show", "--output", "json"])
        assert result.exit_code == 0, result.output
        assert "default" in result.output

    def test_version_shows_base_url(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_mock_httpx()):
            result = runner.invoke(app, ["version", "show", "--output", "json"])
        assert result.exit_code == 0, result.output
        assert "localhost" in result.output
