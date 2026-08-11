"""Tests for NewsFetcherTool."""

import json
import os
from unittest.mock import patch

import pytest
import requests
import requests_mock as rm

from src.tools.news_fetcher_tool import NewsFetcherTool


@pytest.fixture
def tool():
    """Create a NewsFetcherTool instance."""
    return NewsFetcherTool()


@pytest.fixture(autouse=True)
def set_api_key(monkeypatch):
    """Set the SERPER_API_KEY env var for all tests."""
    monkeypatch.setenv("SERPER_API_KEY", "test-key-123")


SAMPLE_SERPER_RESPONSE = {
    "news": [
        {
            "title": "AI Makes Breakthrough in Medicine",
            "link": "https://example.com/article1",
            "snippet": "Researchers have achieved a major breakthrough...",
            "date": "2 hours ago",
            "source": "TechDaily",
            "imageUrl": "https://example.com/img1.jpg",
        },
        {
            "title": "New AI Model Released",
            "link": "https://example.com/article2",
            "snippet": "A powerful new AI model has been released...",
            "date": "5 hours ago",
            "source": "AI Weekly",
        },
        {
            "title": "AI Makes Breakthrough in Medicine",  # Duplicate title+link
            "link": "https://example.com/article1",
            "snippet": "Same article from another feed...",
            "date": "2 hours ago",
            "source": "TechDaily",
        },
    ]
}


class TestNewsFetcherToolHappyPath:
    """Happy path tests for NewsFetcherTool."""

    def test_fetches_and_normalizes_articles(self, tool):
        """Should fetch, normalize, and deduplicate articles."""
        with rm.Mocker() as m:
            m.post("https://google.serper.dev/news", json=SAMPLE_SERPER_RESPONSE)

            result = tool._run(topic="AI", num_results=10)

            assert isinstance(result, list)
            # Should deduplicate: 3 raw → 2 unique
            assert len(result) == 2

            # Check normalized structure
            article = result[0]
            assert article["title"] == "AI Makes Breakthrough in Medicine"
            assert article["link"] == "https://example.com/article1"
            assert article["snippet"] == "Researchers have achieved a major breakthrough..."
            assert article["date"] == "2 hours ago"
            assert article["source"] == "TechDaily"
            # imageUrl should NOT be in normalized output
            assert "imageUrl" not in article

    def test_sends_correct_request(self, tool):
        """Should send the right headers and payload to Serper."""
        with rm.Mocker() as m:
            m.post("https://google.serper.dev/news", json=SAMPLE_SERPER_RESPONSE)

            tool._run(topic="crypto", num_results=5)

            assert m.called
            req = m.last_request
            assert req.headers["X-API-KEY"] == "test-key-123"
            assert req.headers["Content-Type"] == "application/json"
            body = json.loads(req.body)
            assert body["q"] == "crypto"
            assert body["num"] == 5


class TestNewsFetcherToolErrorPaths:
    """Error path tests for NewsFetcherTool."""

    def test_returns_empty_list_on_http_error(self, tool):
        """Should return an empty list on non-200 HTTP response."""
        with rm.Mocker() as m:
            m.post("https://google.serper.dev/news", status_code=500)

            result = tool._run(topic="AI")

            assert result == []

    def test_returns_empty_list_when_no_news(self, tool):
        """Should return an empty list when Serper returns no news articles."""
        with rm.Mocker() as m:
            m.post("https://google.serper.dev/news", json={"news": []})

            result = tool._run(topic="obscuretopic123")

            assert result == []

    def test_returns_empty_list_when_missing_api_key(self, tool, monkeypatch):
        """Should return an empty list when SERPER_API_KEY is not set."""
        monkeypatch.delenv("SERPER_API_KEY", raising=False)

        result = tool._run(topic="AI")

        assert result == []

    def test_returns_empty_list_on_network_error(self, tool):
        """Should return an empty list on network/connection error."""
        with rm.Mocker() as m:
            m.post(
                "https://google.serper.dev/news",
                exc=requests.exceptions.ConnectionError("Network unreachable"),
            )

            result = tool._run(topic="AI")

            assert result == []
