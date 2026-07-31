"""
Shared fixtures and helpers for CLI tests.
Path setup is handled by the root conftest.py which pytest loads first.
"""
import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock
from typer.testing import CliRunner
from cli.main import app

runner = CliRunner()


@pytest.fixture
def isolated_home(tmp_path, monkeypatch):
    """Redirect home directory so CLI config doesn't touch real ~/.llm-engine."""
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    return tmp_path


@pytest.fixture
def logged_in(isolated_home):
    """Pre-populate a valid profile so commands don't fail on missing config."""
    from cli.profiles import save_config, Config, Profile
    config = Config(
        active_profile="default",
        profiles={
            "default": Profile(
                name="default",
                base_url="http://localhost:8000",
                api_key="test-api-key-123",
            )
        }
    )
    save_config(config)
    return config


def mock_client(
    chat_response=None,
    models_response=None,
    providers_response=None,
    plugins_response=None,
    routing_response=None,
    tracing_response=None,
):
    """Build a fully mocked LLMEngineClient."""
    client = MagicMock()
    client.chat.return_value = chat_response or {"choices": [{"message": {"content": "OK"}}]}
    client.models.list.return_value = models_response or [{"id": "gpt-4", "object": "model"}]
    client.providers.health.return_value = providers_response or {"status": "healthy"}
    client.plugins.list.return_value = plugins_response or [{"name": "plugin-a"}]
    client.routing.get.return_value = routing_response or {"strategy": "round_robin"}
    client.tracing.status.return_value = tracing_response or {"enabled": True}
    return client
