"""
Tests for: llm-engine auth login / logout / whoami
"""
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app


class TestAuthLogin:
    def test_login_saves_profile(self, isolated_home):
        result = runner.invoke(app, [
            "auth", "login",
            "--profile", "myprofile",
            "--base-url", "http://localhost:8000",
            "--api-key", "secret-key-abc",
        ])
        assert result.exit_code == 0, result.output
        assert "myprofile" in result.output or "success" in result.output.lower()

    def test_login_defaults_to_default_profile(self, isolated_home):
        result = runner.invoke(app, [
            "auth", "login",
            "--base-url", "http://localhost:9000",
            "--api-key", "another-key",
        ])
        assert result.exit_code == 0, result.output

    def test_login_persists_to_disk(self, isolated_home):
        from cli.profiles import load_config
        runner.invoke(app, [
            "auth", "login",
            "--profile", "persist-test",
            "--base-url", "http://example.com",
            "--api-key", "mykey",
        ])
        config = load_config()
        assert "persist-test" in config.profiles
        assert config.profiles["persist-test"].api_key == "mykey"
        assert config.profiles["persist-test"].base_url == "http://example.com"

    def test_login_sets_active_profile(self, isolated_home):
        from cli.profiles import load_config
        runner.invoke(app, [
            "auth", "login",
            "--profile", "new-active",
            "--base-url", "http://active.example.com",
            "--api-key", "activekey",
        ])
        config = load_config()
        assert config.active_profile == "new-active"


class TestAuthLogout:
    def test_logout_clears_api_key(self, isolated_home, logged_in):
        result = runner.invoke(app, ["auth", "logout", "--profile", "default"])
        assert result.exit_code == 0, result.output
        from cli.profiles import load_config
        config = load_config()
        assert config.profiles["default"].api_key is None

    def test_logout_nonexistent_profile(self, isolated_home):
        result = runner.invoke(app, ["auth", "logout", "--profile", "ghost"])
        assert result.exit_code != 0
        assert "not found" in result.output.lower()

    def test_logout_without_login_is_safe(self, isolated_home):
        result = runner.invoke(app, ["auth", "logout"])
        # Should not crash even with no profile data
        assert result.exit_code in (0, 1)


class TestAuthWhoami:
    def test_whoami_when_not_logged_in(self, isolated_home):
        result = runner.invoke(app, ["auth", "whoami"])
        assert result.exit_code != 0

    def test_whoami_when_logged_in(self, isolated_home, logged_in):
        with patch("cli.commands.auth.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.return_value = {"status": "healthy"}
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["auth", "whoami"])
            assert result.exit_code == 0, result.output

    def test_whoami_when_api_fails(self, isolated_home, logged_in):
        with patch("cli.commands.auth.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = Exception("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["auth", "whoami"])
            assert result.exit_code != 0
