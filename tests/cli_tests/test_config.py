"""
Tests for: llm-engine config show / profile list / add / use / remove
"""
import pytest
from tests.cli_tests.conftest import runner, app
from cli.profiles import load_config, save_config, Config, Profile


class TestConfigShow:
    def test_show_default_config(self, isolated_home):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0, result.output

    def test_show_yaml_output(self, isolated_home):
        result = runner.invoke(app, ["config", "show", "--output", "yaml"])
        assert result.exit_code == 0, result.output
        assert "active_profile" in result.output or "default" in result.output

    def test_show_json_output(self, isolated_home):
        result = runner.invoke(app, ["config", "show", "--output", "json"])
        assert result.exit_code == 0, result.output

    def test_show_after_login(self, isolated_home, logged_in):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0, result.output
        assert "default" in result.output


class TestProfileList:
    def test_list_shows_default(self, isolated_home):
        result = runner.invoke(app, ["config", "profile", "list"])
        assert result.exit_code == 0, result.output
        assert "default" in result.output

    def test_list_shows_active_marker(self, isolated_home, logged_in):
        result = runner.invoke(app, ["config", "profile", "list"])
        assert result.exit_code == 0, result.output

    def test_list_multiple_profiles(self, isolated_home):
        save_config(Config(
            active_profile="staging",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "staging": Profile(name="staging", base_url="http://staging.example.com"),
                "production": Profile(name="production", base_url="https://api.example.com"),
            }
        ))
        result = runner.invoke(app, ["config", "profile", "list"])
        assert result.exit_code == 0, result.output
        assert "staging" in result.output
        assert "production" in result.output


class TestProfileAdd:
    def test_add_new_profile(self, isolated_home):
        result = runner.invoke(app, [
            "config", "profile", "add", "dev",
            "--url", "http://dev.example.com",
            "--api-key", "dev-key-123",
        ])
        assert result.exit_code == 0, result.output
        config = load_config()
        assert "dev" in config.profiles
        assert config.profiles["dev"].base_url == "http://dev.example.com"
        assert config.profiles["dev"].api_key == "dev-key-123"

    def test_add_profile_with_org_id(self, isolated_home):
        result = runner.invoke(app, [
            "config", "profile", "add", "enterprise",
            "--url", "https://enterprise.example.com",
            "--api-key", "ent-key",
            "--org-id", "org-12345",
        ])
        assert result.exit_code == 0, result.output
        config = load_config()
        assert config.profiles["enterprise"].organization_id == "org-12345"

    def test_add_profile_without_api_key(self, isolated_home):
        result = runner.invoke(app, [
            "config", "profile", "add", "anon",
            "--url", "http://localhost:8000",
        ])
        assert result.exit_code == 0, result.output
        config = load_config()
        assert "anon" in config.profiles

    def test_add_overwrites_existing_profile(self, isolated_home, logged_in):
        runner.invoke(app, [
            "config", "profile", "add", "default",
            "--url", "http://new-url.example.com",
            "--api-key", "new-key",
        ])
        config = load_config()
        assert config.profiles["default"].base_url == "http://new-url.example.com"


class TestProfileUse:
    def test_use_switches_active_profile(self, isolated_home):
        save_config(Config(
            active_profile="default",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "staging": Profile(name="staging", base_url="http://staging.example.com"),
            }
        ))
        result = runner.invoke(app, ["config", "profile", "use", "staging"])
        assert result.exit_code == 0, result.output
        config = load_config()
        assert config.active_profile == "staging"

    def test_use_nonexistent_profile_fails(self, isolated_home):
        result = runner.invoke(app, ["config", "profile", "use", "nonexistent"])
        assert result.exit_code != 0
        assert "not found" in result.output.lower()


class TestProfileRemove:
    def test_remove_profile(self, isolated_home):
        save_config(Config(
            active_profile="default",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "temp": Profile(name="temp", base_url="http://temp.example.com"),
            }
        ))
        result = runner.invoke(app, ["config", "profile", "remove", "temp"])
        assert result.exit_code == 0, result.output
        config = load_config()
        assert "temp" not in config.profiles

    def test_remove_default_profile_blocked(self, isolated_home):
        result = runner.invoke(app, ["config", "profile", "remove", "default"])
        assert result.exit_code != 0
        assert "default" in result.output.lower()

    def test_remove_active_profile_resets_to_default(self, isolated_home):
        save_config(Config(
            active_profile="custom",
            profiles={
                "default": Profile(name="default", base_url="http://localhost:8000"),
                "custom": Profile(name="custom", base_url="http://custom.example.com"),
            }
        ))
        runner.invoke(app, ["config", "profile", "remove", "custom"])
        config = load_config()
        assert config.active_profile == "default"

    def test_remove_nonexistent_profile_fails(self, isolated_home):
        result = runner.invoke(app, ["config", "profile", "remove", "ghost"])
        assert result.exit_code != 0
