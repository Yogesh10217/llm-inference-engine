"""
Tests for: llm-engine chat create / stream
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app


CHAT_RESPONSE = {
    "id": "chatcmpl-abc",
    "object": "chat.completion",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello, world!"}}]
}

STREAM_CHUNKS = [
    json.dumps({"choices": [{"delta": {"content": "Hello"}}]}),
    json.dumps({"choices": [{"delta": {"content": ", "}}]}),
    json.dumps({"choices": [{"delta": {"content": "world!"}}]}),
    json.dumps({"choices": [{"delta": {}}]}),  # empty delta, should be skipped
]


class TestChatCreate:
    def test_basic_create(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=CHAT_RESPONSE))
            result = runner.invoke(app, [
                "chat", "create", "--model", "gpt-4", "--message", "Hello"
            ])
            assert result.exit_code == 0, result.output

    def test_create_with_json_output(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=CHAT_RESPONSE))
            result = runner.invoke(app, [
                "chat", "create", "--model", "gpt-4", "--message", "Hello", "--output", "json"
            ])
            assert result.exit_code == 0, result.output
            assert "chatcmpl-abc" in result.output

    def test_create_with_yaml_output(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=CHAT_RESPONSE))
            result = runner.invoke(app, [
                "chat", "create", "--model", "gpt-4", "--message", "Hello", "--output", "yaml"
            ])
            assert result.exit_code == 0, result.output

    def test_create_with_system_prompt(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = CHAT_RESPONSE
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "create",
                "--model", "gpt-4",
                "--message", "Hello",
                "--system", "You are a helpful assistant.",
            ])
            assert result.exit_code == 0, result.output
            # Verify system message was passed
            call_args = mock_client.chat.call_args
            messages = call_args[1]["messages"]
            assert any(m["role"] == "system" for m in messages)

    def test_create_api_error(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = Exception("500 Internal Server Error")
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "create", "--model", "gpt-4", "--message", "Hello"
            ])
            assert result.exit_code != 0
            assert "500" in result.output or "Error" in result.output

    def test_create_connection_refused(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = ConnectionError("Connection refused")
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "create", "--model", "gpt-4", "--message", "Test"
            ])
            assert result.exit_code != 0


class TestChatStream:
    def test_basic_stream(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter(STREAM_CHUNKS)
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream", "--model", "gpt-4", "--message", "Hello"
            ])
            assert result.exit_code == 0, result.output
            assert "Hello" in result.output

    def test_stream_concatenates_chunks(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter(STREAM_CHUNKS)
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream", "--model", "gpt-4", "--message", "Hello"
            ])
            assert "Hello" in result.output
            assert "world" in result.output

    def test_stream_with_system_prompt(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter(STREAM_CHUNKS)
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream",
                "--model", "gpt-4",
                "--message", "Hello",
                "--system", "Be concise.",
            ])
            assert result.exit_code == 0, result.output
            call_args = mock_client.chat.call_args
            assert call_args[1]["stream"] is True

    def test_stream_error_handling(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = Exception("Stream broken")
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream", "--model", "gpt-4", "--message", "Hello"
            ])
            assert result.exit_code != 0

    def test_stream_skips_empty_content(self, isolated_home, logged_in):
        """Chunks with empty/missing content should not produce output."""
        chunks = [
            json.dumps({"choices": [{"delta": {}}]}),
            json.dumps({"choices": [{"delta": {"content": ""}}]}),
            json.dumps({"choices": [{"delta": {"content": "Final"}}]}),
        ]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter(chunks)
            mock_get.return_value = mock_client
            result = runner.invoke(app, [
                "chat", "stream", "--model", "gpt-4", "--message", "Test"
            ])
            assert result.exit_code == 0, result.output
            assert "Final" in result.output
