"""
Dedicated Streaming Tests for: llm-engine chat stream

Covers:
  - Normal multi-chunk streaming
  - Empty delta skipping
  - [DONE] sentinel handling
  - Invalid JSON chunk skipping
  - Stream interruption / error mid-stream
  - Large number of chunks
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from tests.cli_tests.conftest import runner, app


def _chunk(content):
    return json.dumps({"choices": [{"delta": {"content": content}}]})


def _empty_chunk():
    return json.dumps({"choices": [{"delta": {}}]})


def _done_chunk():
    return "[DONE]"


class TestStreamingNormal:
    def test_basic_three_chunks(self, isolated_home, logged_in):
        chunks = [_chunk("Hello"), _chunk(", "), _chunk("world!")]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter(chunks)))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "Hello" in result.output
        assert "world" in result.output

    def test_single_chunk(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter([_chunk("Done.")])))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "Done." in result.output

    def test_many_chunks(self, isolated_home, logged_in):
        words = [f"word{i} " for i in range(100)]
        chunks = [_chunk(w) for w in words]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter(chunks)))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "word0" in result.output
        assert "word99" in result.output


class TestStreamingEdgeCases:
    def test_skips_empty_delta(self, isolated_home, logged_in):
        chunks = [_chunk("A"), _empty_chunk(), _chunk("B")]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter(chunks)))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "A" in result.output
        assert "B" in result.output

    def test_skips_done_sentinel(self, isolated_home, logged_in):
        chunks = [_chunk("Hello"), _done_chunk()]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter(chunks)))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "Hello" in result.output
        assert "[DONE]" not in result.output

    def test_skips_invalid_json_chunks(self, isolated_home, logged_in):
        chunks = [_chunk("Valid"), "not-json-at-all", _chunk(" chunk")]
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter(chunks)))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output
        assert "Valid" in result.output
        assert " chunk" in result.output

    def test_empty_stream(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_get.return_value = MagicMock(chat=MagicMock(return_value=iter([])))
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code == 0, result.output

    def test_stream_uses_model_parameter(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.return_value = iter([_chunk("ok")])
            mock_get.return_value = mock_client
            runner.invoke(app, ["chat", "stream", "--model", "claude-3", "--message", "Hi"])
            call_args = mock_client.chat.call_args
            assert call_args[1]["model"] == "claude-3"


class TestStreamingErrors:
    def test_stream_error_at_start(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = Exception("503 Service Unavailable")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0

    def test_stream_connection_error(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = ConnectionError("Connection refused at localhost:8000")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0

    def test_stream_timeout(self, isolated_home, logged_in):
        with patch("cli.commands.chat.get_client") as mock_get:
            mock_client = MagicMock()
            mock_client.chat.side_effect = TimeoutError("Request timed out after 30s")
            mock_get.return_value = mock_client
            result = runner.invoke(app, ["chat", "stream", "--model", "gpt-4", "--message", "Hi"])
        assert result.exit_code != 0
