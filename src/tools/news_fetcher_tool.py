"""NewsFetcherTool — fetches trending news from Serper.dev News API."""

import logging
import os
from typing import Any, Type

import requests
from pydantic import BaseModel, Field

try:
    from crewai.tools import BaseTool
except ImportError:
    BaseTool = object  # Fallback for Vercel API which doesn't install crewai

logger = logging.getLogger(__name__)


class NewsFetcherInput(BaseModel):
    """Input schema for NewsFetcherTool."""

    topic: str = Field(
        ..., description="The news topic to search for (e.g. 'AI', 'tech', 'crypto')."
    )
    num_results: int = Field(
        default=10,
        description="Number of news results to fetch (max 100).",
        ge=1,
        le=100,
    )


class NewsArticle(BaseModel):
    """A single normalized news article."""

    title: str
    link: str
    snippet: str
    date: str
    source: str


class NewsFetcherTool(BaseTool):
    """Fetches the latest trending news articles for a given topic using the
    Serper.dev News API. Returns a deduplicated list of normalized articles."""

    name: str = "News Fetcher"
    description: str = (
        "Searches for the latest news articles on a specific topic using the "
        "Serper.dev News API. Returns a list of articles with title, link, "
        "snippet, date, and source. Use this to gather raw news data for "
        "summarization."
    )
    args_schema: Type[BaseModel] = NewsFetcherInput

    def _run(self, topic: str, num_results: int = 10) -> list[dict[str, str]]:
        """Fetch news articles from Serper.dev."""
        api_key = os.environ.get("SERPER_API_KEY")
        if not api_key:
            logger.error("SERPER_API_KEY environment variable is not set.")
            return []

        url = "https://google.serper.dev/news"
        headers = {
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
        }
        payload = {"q": topic, "num": num_results}

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.warning(
                "Serper API request failed for topic '%s': %s", topic, exc
            )
            return []

        data = response.json()
        raw_articles = data.get("news", [])

        if not raw_articles:
            logger.warning("No news articles found for topic '%s'.", topic)
            return []

        # Normalize and deduplicate
        seen: set[str] = set()
        articles: list[dict[str, str]] = []

        for item in raw_articles:
            title = (item.get("title") or "").strip()
            link = (item.get("link") or "").strip()

            # Deduplicate by normalized title + link
            dedup_key = f"{title.lower()}|{link.lower()}"
            if dedup_key in seen or not title or not link:
                continue
            seen.add(dedup_key)

            articles.append(
                {
                    "title": title,
                    "link": link,
                    "snippet": (item.get("snippet") or "").strip(),
                    "date": (item.get("date") or "").strip(),
                    "source": (item.get("source") or "").strip(),
                }
            )

        logger.info(
            "Fetched %d unique articles for topic '%s'.", len(articles), topic
        )
        return articles
