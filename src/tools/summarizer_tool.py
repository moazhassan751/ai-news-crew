"""SummarizerTool — deduplicates and summarizes news articles via Groq LLM."""

import json
import logging
import os
from typing import Any, Type

from openai import OpenAI
from pydantic import BaseModel, Field

try:
    from crewai.tools import BaseTool
except ImportError:
    BaseTool = object  # Fallback for Vercel API which doesn't install crewai

logger = logging.getLogger(__name__)


class SummarizerInput(BaseModel):
    """Input schema for SummarizerTool."""

    articles: Any = Field(
        ...,
        description=(
            "A JSON string representing a list of article dicts, each with keys: "
            "title, link, snippet, date, source. Pass the raw output from the "
            "News Fetcher tool."
        ),
    )


class SummaryItem(BaseModel):
    """A single summarized news item — the canonical output structure."""

    headline: str = Field(description="A concise, rewritten headline.")
    summary: str = Field(description="A 2-3 sentence summary of the article.")
    source_url: str = Field(description="The original article URL.")
    date: str = Field(description="Publication date of the article.")


SUMMARIZER_SYSTEM_PROMPT = """\
You are a senior news editor. You will receive a list of raw news articles \
(title, snippet, link, source, date) on a specific topic.

Your job:
1. Remove duplicate or near-duplicate stories (same event covered by different outlets).
2. For each remaining unique story, produce a structured summary.
3. Rank the stories by importance/relevance (most important first).

Return ONLY a valid JSON array. Each element must have exactly these keys:
- "headline": A concise, rewritten headline (not a copy of the original title).
- "summary": A 2-3 sentence summary capturing the key facts.
- "source_url": The original article URL (use the "link" field from the input).
- "date": The publication date.

Do NOT include any text outside the JSON array. No markdown, no explanation.\
"""


class SummarizerTool(BaseTool):
    """Cleans, deduplicates, and summarizes a batch of raw news articles using
    a Groq-hosted LLM. Returns a ranked list of structured summary items."""

    name: str = "News Summarizer"
    description: str = (
        "Takes a JSON string of raw news articles (from the News Fetcher) and "
        "produces a deduplicated, ranked list of structured summaries. Each "
        "summary includes a rewritten headline, 2-3 sentence summary, source "
        "URL, and date. Returns a JSON array of summary objects."
    )
    args_schema: Type[BaseModel] = SummarizerInput

    def _run(self, articles: str) -> str:
        """Summarize articles via Groq LLM."""
        # Parse input
        try:
            article_list = json.loads(articles) if isinstance(articles, str) else articles
        except (json.JSONDecodeError, TypeError) as exc:
            logger.error("Failed to parse articles input: %s", exc)
            return "[]"

        if not article_list:
            logger.warning("No articles to summarize.")
            return "[]"

        # Build the Groq client via OpenAI SDK
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            logger.error("GROQ_API_KEY environment variable is not set.")
            return "[]"

        client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )

        user_prompt = (
            "Here are the raw news articles to process:\n\n"
            + json.dumps(article_list, indent=2)
        )

        try:
            completion = client.chat.completions.create(
                model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
                messages=[
                    {"role": "system", "content": SUMMARIZER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=4096,
            )
            raw_response = completion.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("Groq LLM call failed: %s", exc)
            return "[]"

        # Validate the response is valid JSON
        try:
            # Strip markdown code fences if present
            cleaned = raw_response
            if cleaned.startswith("```"):
                # Remove opening fence (```json or ```)
                cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            summaries = json.loads(cleaned)
            # Validate each item against our schema
            validated = []
            for item in summaries:
                try:
                    validated.append(SummaryItem(**item).model_dump())
                except Exception:
                    # Skip malformed items
                    logger.warning("Skipping malformed summary item: %s", item)
            return json.dumps(validated)
        except json.JSONDecodeError:
            logger.error("LLM returned invalid JSON: %s", raw_response[:200])
            return "[]"
