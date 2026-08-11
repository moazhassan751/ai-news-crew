"""Tests for SlackBotTool."""

import json
import os
from unittest.mock import MagicMock, patch

import pytest
from slack_sdk.errors import SlackApiError

from src.tools.slack_tool import SlackBotTool


@pytest.fixture
def tool():
    """Create a SlackBotTool instance."""
    return SlackBotTool()


@pytest.fixture(autouse=True)
def set_slack_token(monkeypatch):
    """Set the SLACK_BOT_TOKEN env var for all tests."""
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-test-token")


SAMPLE_ITEMS = json.dumps([
    {
        "headline": "Major AI Breakthrough",
        "summary": "Researchers achieved a significant breakthrough in AI.",
        "source_url": "https://example.com/1",
    },
    {
        "headline": "New Crypto Regulation",
        "summary": "Regulators announce new cryptocurrency rules.",
        "source_url": "https://example.com/2",
    },
])


class TestSlackBotToolHappyPath:
    """Happy path tests for SlackBotTool."""

    @patch("src.tools.slack_tool.WebClient")
    def test_posts_message_successfully(self, mock_webclient_cls, tool):
        """Should post a formatted Block Kit message to Slack."""
        mock_client = MagicMock()
        mock_webclient_cls.return_value = mock_client
        mock_client.chat_postMessage.return_value = {"ok": True, "ts": "123.456"}

        result = tool._run(channel="C01TEST", items=SAMPLE_ITEMS)

        assert "Successfully posted 2 stories" in result
        mock_client.chat_postMessage.assert_called_once()

        # Verify Block Kit structure
        call_kwargs = mock_client.chat_postMessage.call_args[1]
        assert call_kwargs["channel"] == "C01TEST"
        blocks = call_kwargs["blocks"]
        assert blocks[0]["type"] == "header"
        assert blocks[1]["type"] == "divider"
        # Each story = section + divider = 2 blocks, plus header + divider = 2
        # Total = 2 + 2*2 = 6 blocks
        assert len(blocks) == 6

    @patch("src.tools.slack_tool.WebClient")
    def test_block_kit_contains_headlines(self, mock_webclient_cls, tool):
        """Should include bold headlines and source links in blocks."""
        mock_client = MagicMock()
        mock_webclient_cls.return_value = mock_client
        mock_client.chat_postMessage.return_value = {"ok": True, "ts": "123.456"}

        tool._run(channel="C01TEST", items=SAMPLE_ITEMS)

        blocks = mock_client.chat_postMessage.call_args[1]["blocks"]
        section_blocks = [b for b in blocks if b["type"] == "section"]
        assert len(section_blocks) == 2

        first_text = section_blocks[0]["text"]["text"]
        assert "*Major AI Breakthrough*" in first_text
        assert "https://example.com/1" in first_text


class TestSlackBotToolErrorPaths:
    """Error path tests for SlackBotTool."""

    def test_returns_error_when_token_missing(self, tool, monkeypatch):
        """Should return an error message when SLACK_BOT_TOKEN is not set."""
        monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)

        result = tool._run(channel="C01TEST", items=SAMPLE_ITEMS)

        assert "Error" in result
        assert "SLACK_BOT_TOKEN" in result

    @patch("src.tools.slack_tool.WebClient")
    def test_handles_slack_api_error(self, mock_webclient_cls, tool):
        """Should handle SlackApiError without crashing."""
        mock_client = MagicMock()
        mock_webclient_cls.return_value = mock_client
        mock_client.chat_postMessage.side_effect = SlackApiError(
            message="channel_not_found",
            response={"ok": False, "error": "channel_not_found"},
        )

        result = tool._run(channel="C_INVALID", items=SAMPLE_ITEMS)

        assert "Slack API error" in result
        assert "channel_not_found" in result

    def test_handles_invalid_items_json(self, tool):
        """Should return an error message on invalid JSON input."""
        result = tool._run(channel="C01TEST", items="not json {{{")

        assert "Error" in result

    @patch("src.tools.slack_tool.WebClient")
    def test_handles_empty_items(self, mock_webclient_cls, tool):
        """Should return a message when there are no items to post."""
        result = tool._run(channel="C01TEST", items="[]")

        assert "No items" in result
