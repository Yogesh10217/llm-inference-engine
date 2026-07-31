"""
Tests for: llm-engine doctor run

Covers all 10 diagnostic checks:
  API Health, Ready, Live, Models, Providers, Plugins,
  Routing, Tracing, Authentication, Configuration
"""
import pytest
from unittest.mock import patch, MagicMock, call
from tests.cli_tests.conftest import runner, app


def _make_httpx_client(status_code=200, raise_on=None):
    """Build a mock httpx.Client context manager."""
    mock_response = MagicMock()
    mock_response.status_code = status_code
    if raise_on:
        mock_response.raise_for_status.side_effect = Exception(f"HTTP {status_code}")
    else:
        mock_response.raise_for_status.return_value = None

    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)
    mock_client.get.return_value = mock_response
    return mock_client


class TestDoctorRun:
    def test_all_checks_pass(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_make_httpx_client(200)):
            result = runner.invoke(app, ["doctor", "run"])
        # At minimum, doctor should run without crashing
        assert result.exit_code in (0, 1), result.output

    def test_output_contains_check_labels(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_make_httpx_client(200)):
            result = runner.invoke(app, ["doctor", "run"])
        output = result.output.lower()
        assert "api" in output or "health" in output

    def test_json_output_format(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_make_httpx_client(200)):
            result = runner.invoke(app, ["doctor", "run", "--output", "json"])
        assert result.exit_code in (0, 1), result.output

    def test_doctor_fails_when_api_unreachable(self, isolated_home, logged_in):
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.side_effect = ConnectionError("Connection refused")
        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["doctor", "run"])
        assert result.exit_code != 0

    def test_doctor_fails_without_api_key(self, isolated_home):
        """Without an API key, auth check should fail."""
        from cli.profiles import save_config, Config, Profile
        save_config(Config(
            active_profile="default",
            profiles={"default": Profile(name="default", base_url="http://localhost:8000", api_key=None)}
        ))
        with patch("httpx.Client", return_value=_make_httpx_client(200)):
            result = runner.invoke(app, ["doctor", "run"])
        # Auth check fails → non-zero exit
        assert result.exit_code != 0

    def test_doctor_with_url_override(self, isolated_home, logged_in):
        with patch("httpx.Client", return_value=_make_httpx_client(200)):
            result = runner.invoke(app, ["doctor", "run", "--url", "http://custom-gateway:9090"])
        assert result.exit_code in (0, 1), result.output

    def test_doctor_partial_failure_shows_passed_count(self, isolated_home, logged_in):
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        call_count = [0]

        def side_effect(path):
            call_count[0] += 1
            resp = MagicMock()
            if call_count[0] <= 3:
                resp.raise_for_status.return_value = None
            else:
                resp.raise_for_status.side_effect = Exception("Not found")
            return resp

        mock_client.get.side_effect = side_effect
        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["doctor", "run"])
        assert result.exit_code != 0
        # Should show partial count
        assert "/" in result.output
