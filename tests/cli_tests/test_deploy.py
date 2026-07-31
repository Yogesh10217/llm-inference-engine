"""
Tests for: llm-engine deploy status
"""
import pytest
from tests.cli_tests.conftest import runner, app


class TestDeployStatus:
    def test_status_succeeds(self, isolated_home, logged_in):
        result = runner.invoke(app, ["deploy", "status"])
        assert result.exit_code == 0, result.output

    def test_status_output_contains_active(self, isolated_home, logged_in):
        result = runner.invoke(app, ["deploy", "status"])
        assert result.exit_code == 0, result.output
        assert "active" in result.output.lower() or "healthy" in result.output.lower()

    def test_status_no_auth_required(self, isolated_home):
        """deploy status should work even without a profile."""
        result = runner.invoke(app, ["deploy", "status"])
        assert result.exit_code == 0, result.output

    def test_help_text_present(self):
        result = runner.invoke(app, ["deploy", "--help"])
        assert result.exit_code == 0, result.output
        assert "deploy" in result.output.lower() or "provision" in result.output.lower()
