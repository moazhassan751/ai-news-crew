"""Tests for SummarizerTool."""

import json
import os
from unittest.mock import MagicMock, patch

import pytest

from src.tools.summarizer_tool import SummarizerTool, SummaryItem


@pytest.fixture
def tool():
    """Create a SummarizerTool instance."""
    return SummarizerTool()


@pytest.fixture(autouse=True)
def set_api_key(monkeypatch):
    """Set the GROQ_API_KEY env var for all tests."""
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")


SAMPLE_ARTICLES = json.dumps([
    {
        "title": "AI Makes Breakthrough",
        "link": "https://example.com/1",
        "snippet": "A major AI breakthrough...",
        "date": "2 hours ago",
        "source": "TechDaily",
    },
    {
        "title": "New Crypto Regulation",
        "link": "https://example.com/2",
        "snippet": "Regulators announce new rules...",
        "date": "4 hours ago",
        "source": "Finance Post",
    },
])

SAMPLE_LLM_RESPONSE = json.dumps([
    {
        "headline": "Major AI Breakthrough in Medicine",
        "summary": "Researchers achieved a significant breakthrough. This could transform healthcare.",
        "source_url": "https://example.com/1",
        "date": "2 hours ago",
    },
    {
        "headline": "New Cryptocurrency Regulations Announced",
        "summary": "Financial regulators have unveiled new rules. The changes take effect next month.",
        "source_url": "https://example.com/2",
        "date": "4 hours ago",
    },
])


def _mock_openai_response(content: str) -> MagicMock:
    """Create a mock OpenAI chat completion response."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = content
    return mock_response


class TestSummarizerToolHappyPath:
    """Happy path tests for SummarizerTool."""

    @patch("src.tools.summarizer_tool.OpenAI")
    def test_summarizes_articles(self, mock_openai_cls, tool):
        """Should produce structured summaries from raw articles."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _mock_openai_response(
            SAMPLE_LLM_RESPONSE
        )

        result = tool._run(articles=SAMPLE_ARTICLES)
        summaries = json.loads(result)

        assert isinstance(summaries, list)
        assert len(summaries) == 2

        # Validate structure via SummaryItem
        item = SummaryItem(**summaries[0])
        assert item.headline == "Major AI Breakthrough in Medicine"
        assert "breakthrough" in item.summary.lower()
        assert item.source_url == "https://example.com/1"

    @patch("src.tools.summarizer_tool.OpenAI")
    def test_strips_markdown_fences(self, mock_openai_cls, tool):
        """Should handle LLM responses wrapped in markdown code fences."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        fenced_response = f"```json\n{SAMPLE_LLM_RESPONSE}\n```"
        mock_client.chat.completions.create.return_value = _mock_openai_response(
            fenced_response
        )

        result = tool._run(articles=SAMPLE_ARTICLES)
        summaries = json.loads(result)

        assert len(summaries) == 2


class TestSummarizerToolErrorPaths:
    """Error path tests for SummarizerTool."""

    def test_returns_empty_on_invalid_input(self, tool):
        """Should return empty JSON array on unparseable input."""
        result = tool._run(articles="not valid json {{{")

        assert result == "[]"

    def test_returns_empty_on_empty_articles(self, tool):
        """Should return empty JSON array when articles list is empty."""
        result = tool._run(articles="[]")

        assert result == "[]"

    def test_returns_empty_when_missing_api_key(self, tool, monkeypatch):
        """Should return empty JSON array when GROQ_API_KEY is not set."""
        monkeypatch.delenv("GROQ_API_KEY", raising=False)

        result = tool._run(articles=SAMPLE_ARTICLES)

        assert result == "[]"

    @patch("src.tools.summarizer_tool.OpenAI")
    def test_returns_empty_on_llm_error(self, mock_openai_cls, tool):
        """Should return empty JSON array when LLM call fails."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.side_effect = Exception("API down")

        result = tool._run(articles=SAMPLE_ARTICLES)

        assert result == "[]"

    @patch("src.tools.summarizer_tool.OpenAI")
    def test_returns_empty_on_invalid_llm_json(self, mock_openai_cls, tool):
        """Should return empty JSON array when LLM returns invalid JSON."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _mock_openai_response(
            "This is not JSON at all, sorry!"
        )

        result = tool._run(articles=SAMPLE_ARTICLES)

        assert result == "[]"
