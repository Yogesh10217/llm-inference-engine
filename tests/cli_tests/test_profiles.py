"""
Multi-profile tests for: llm-engine config profile *

Covers:
  - Multiple profiles coexisting
  - Profile switching across commands
  - Missing config file
  - Invalid/expired tokens
  - Per-command --profile override
"""
import pytest
from tests.cli_tests.conftest import runner, app
from cli.profiles import load_config, save_config, Config, Profile


class TestMultipleProfilesCoexist:
    def test_three_profiles(self, isolated_home):
        for name, url in [("dev", "http://dev.local"), ("staging", "http://staging.local"), ("prod", "https://prod.example.com")]:
            runner.invoke(app, ["config", "profile", "add", name, "--url", url, "--api-key", f"{name}-key"])
        config = load_config()
        assert "dev" in config.profiles
        assert "staging" in config.profiles
        assert "prod" in config.profiles

    def test_profile_data_is_isolated(self, isolated_home):
        runner.invoke(app, ["config", "profile", "add", "a", "--url", "http://a.local", "--api-key", "key-a"])
        runner.invoke(app, ["config", "profile", "add", "b", "--url", "http://b.local", "--api-key", "key-b"])
        config = load_config()
        assert config.profiles["a"].api_key == "key-a"
        assert config.profiles["b"].api_key == "key-b"
        assert config.profiles["a"].base_url != config.profiles["b"].base_url

    def test_switch_between_profiles(self, isolated_home):
        save_config(Config(
            active_profile="default",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "staging": Profile(name="staging", base_url="http://staging.local"),
            }
        ))
        runner.invoke(app, ["config", "profile", "use", "staging"])
        assert load_config().active_profile == "staging"
        runner.invoke(app, ["config", "profile", "use", "default"])
        assert load_config().active_profile == "default"


class TestMissingConfig:
    def test_config_missing_returns_defaults(self, isolated_home):
        """No config file should return sensible defaults, not crash."""
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0, result.output

    def test_profile_list_with_no_config_shows_default(self, isolated_home):
        result = runner.invoke(app, ["config", "profile", "list"])
        assert result.exit_code == 0, result.output
        assert "default" in result.output

    def test_version_with_no_config_does_not_crash(self, isolated_home):
        from unittest.mock import patch, MagicMock
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.side_effect = ConnectionError("No gateway")
        with patch("httpx.Client", return_value=mock_client):
            result = runner.invoke(app, ["version", "show"])
        assert result.exit_code == 0, result.output


class TestInvalidTokens:
    def test_whoami_with_invalid_key_fails(self, isolated_home):
        from unittest.mock import patch, MagicMock
        save_config(Config(
            active_profile="default",
            profiles={"default": Profile(name="default", base_url="http://localhost:8000", api_key="bad-token")}
        ))
        with patch("cli.commands.auth.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.providers.health.side_effect = Exception("401 Unauthorized")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["auth", "whoami"])
        assert result.exit_code != 0

    def test_models_with_expired_token(self, isolated_home, logged_in):
        from unittest.mock import patch, MagicMock
        with patch("cli.commands.models.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.models.list.side_effect = Exception("401 Unauthorized: token expired")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["models", "list"])
        assert result.exit_code != 0
        assert "Error" in result.output or "401" in result.output


class TestPerCommandProfileOverride:
    def test_profile_flag_is_accepted(self, isolated_home):
        save_config(Config(
            active_profile="default",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "dev": Profile(name="dev", base_url="http://dev.local"),
            }
        ))
        result = runner.invoke(app, ["--profile", "dev", "config", "show"])
        assert result.exit_code == 0, result.output

    def test_profile_flag_nonexistent_fails(self, isolated_home):
        result = runner.invoke(app, ["--profile", "ghost", "config", "show"])
        assert result.exit_code != 0
