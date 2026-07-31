"""
CLI Help Tests.

Verifies that --help works on every command group and subcommand,
and that help text is non-empty and informative.
"""
import pytest
from tests.cli_tests.conftest import runner, app


class TestRootHelp:
    def test_root_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0, result.output
        assert "llm-engine" in result.output.lower() or "inference" in result.output.lower()

    def test_root_help_shows_all_commands(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0, result.output
        for cmd in ["auth", "chat", "models", "providers", "plugins",
                    "routing", "tracing", "deploy", "doctor", "config", "version", "sdk"]:
            assert cmd in result.output, f"'{cmd}' missing from root --help"

    def test_root_shows_global_options(self):
        result = runner.invoke(app, ["--help"])
        assert "--verbose" in result.output or "-v" in result.output
        assert "--profile" in result.output or "-p" in result.output


class TestSubcommandHelp:
    @pytest.mark.parametrize("cmd", [
        ["auth", "--help"],
        ["auth", "login", "--help"],
        ["auth", "logout", "--help"],
        ["auth", "whoami", "--help"],
        ["chat", "--help"],
        ["chat", "create", "--help"],
        ["chat", "stream", "--help"],
        ["models", "--help"],
        ["models", "list", "--help"],
        ["providers", "--help"],
        ["providers", "health", "--help"],
        ["plugins", "--help"],
        ["plugins", "list", "--help"],
        ["routing", "--help"],
        ["routing", "config", "--help"],
        ["tracing", "--help"],
        ["tracing", "status", "--help"],
        ["deploy", "--help"],
        ["deploy", "status", "--help"],
        ["doctor", "--help"],
        ["doctor", "run", "--help"],
        ["config", "--help"],
        ["config", "show", "--help"],
        ["config", "profile", "--help"],
        ["version", "--help"],
        ["version", "show", "--help"],
        ["sdk", "--help"],
        ["sdk", "info", "--help"],
        ["sdk", "openapi", "--help"],
    ])
    def test_help_exits_zero(self, cmd):
        result = runner.invoke(app, cmd)
        assert result.exit_code == 0, f"'{' '.join(cmd)}' failed: {result.output}"
        assert len(result.output.strip()) > 0, f"'{' '.join(cmd)}' produced empty help"

    def test_chat_create_help_shows_model_flag(self):
        result = runner.invoke(app, ["chat", "create", "--help"])
        assert result.exit_code == 0
        assert "--model" in result.output or "-m" in result.output

    def test_chat_stream_help_shows_model_flag(self):
        result = runner.invoke(app, ["chat", "stream", "--help"])
        assert result.exit_code == 0
        assert "--model" in result.output

    def test_models_list_help_shows_output_flag(self):
        result = runner.invoke(app, ["models", "list", "--help"])
        assert result.exit_code == 0
        assert "--output" in result.output or "-o" in result.output

    def test_auth_login_help_shows_required_flags(self):
        result = runner.invoke(app, ["auth", "login", "--help"])
        assert result.exit_code == 0
        assert "--base-url" in result.output or "--api-key" in result.output
