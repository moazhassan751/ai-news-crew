"""Crew definition for the AI News Automation Bot.

Uses CrewAI's @CrewBase pattern with YAML-driven agent/task config.
"""

import os
import logging
from pathlib import Path

import litellm
from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, crew, task

from src.tools.news_fetcher_tool import NewsFetcherTool
from src.tools.summarizer_tool import SummarizerTool
from src.tools.slack_tool import SlackBotTool
from src.tools.sheets_logger_tool import SheetsLoggerTool

logger = logging.getLogger(__name__)

# Default topics if NEWS_TOPICS env var is not set
DEFAULT_TOPICS = "AI,tech,finance,crypto"
DEFAULT_NUM_RESULTS = 3


def _strip_cache_breakpoint(messages: list) -> list:
    """Remove cache_breakpoint from messages — unsupported by Groq."""
    return [
        {k: v for k, v in msg.items() if k != "cache_breakpoint"}
        for msg in messages
    ]


def _patch_litellm_for_groq() -> None:
    """Monkey-patch litellm.completion to strip cache_breakpoint from messages.

    CrewAI/litellm injects 'cache_breakpoint' into system messages for
    Anthropic prompt caching. Groq explicitly rejects this field with a 400
    error. Since this field is added after litellm callbacks fire, we wrap
    the completion function itself.
    """
    original_completion = litellm.completion

    def patched_completion(*args, **kwargs):
        if "messages" in kwargs:
            kwargs["messages"] = _strip_cache_breakpoint(kwargs["messages"])
        return original_completion(*args, **kwargs)

    litellm.completion = patched_completion


def _get_llm() -> LLM:
    """Create a Groq-backed LLM instance with cache_breakpoint stripped."""
    _patch_litellm_for_groq()
    return LLM(
        model="groq/llama-3.3-70b-versatile",
        api_key=os.environ.get("GROQ_API_KEY", ""),
        temperature=0.3,
    )


@CrewBase
class NewsAutomationCrew:
    """AI News Automation Crew — fetches, summarizes, and distributes news."""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self):
        self.llm = _get_llm()

    # ── Tools ──────────────────────────────────────────────────────────────

    @agent
    def news_researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["news_researcher"],
            tools=[NewsFetcherTool()],
            llm=self.llm,
            verbose=True,
        )

    @agent
    def news_summarizer(self) -> Agent:
        return Agent(
            config=self.agents_config["news_summarizer"],
            tools=[SummarizerTool()],
            llm=self.llm,
            verbose=True,
        )

    @agent
    def news_publisher(self) -> Agent:
        return Agent(
            config=self.agents_config["news_publisher"],
            tools=[SlackBotTool(), SheetsLoggerTool()],
            llm=self.llm,
            verbose=True,
        )

    # ── Tasks ──────────────────────────────────────────────────────────────

    @task
    def fetch_news(self) -> Task:
        topics = os.environ.get("NEWS_TOPICS", DEFAULT_TOPICS)
        num_results = int(os.environ.get("NEWS_NUM_RESULTS", str(DEFAULT_NUM_RESULTS)))
        return Task(
            config=self.tasks_config["fetch_news"],
            agent=self.news_researcher(),
            inputs={"topics": topics, "num_results": num_results},
        )

    @task
    def summarize_news(self) -> Task:
        return Task(
            config=self.tasks_config["summarize_news"],
            agent=self.news_summarizer(),
            context=[self.fetch_news()],
        )

    @task
    def publish_news(self) -> Task:
        slack_channel = os.environ.get("SLACK_CHANNEL_ID", "")
        spreadsheet_id = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID", "")
        return Task(
            config=self.tasks_config["publish_news"],
            agent=self.news_publisher(),
            context=[self.summarize_news()],
            inputs={
                "slack_channel": slack_channel,
                "spreadsheet_id": spreadsheet_id,
            },
        )

    # ── Crew ───────────────────────────────────────────────────────────────

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )


def run_crew() -> dict:
    """Run the news automation crew and return results.

    Returns a dict with keys: status, result, error (if any).
    """
    topics = os.environ.get("NEWS_TOPICS", DEFAULT_TOPICS)
    num_results = int(os.environ.get("NEWS_NUM_RESULTS", str(DEFAULT_NUM_RESULTS)))
    slack_channel = os.environ.get("SLACK_CHANNEL_ID", "")
    spreadsheet_id = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID", "")

    logger.info(
        "Starting news crew — topics: %s, num_results: %d, channel: %s",
        topics, num_results, slack_channel,
    )

    try:
        news_crew = NewsAutomationCrew()
        result = news_crew.crew().kickoff(
            inputs={
                "topics": topics,
                "num_results": num_results,
                "slack_channel": slack_channel,
                "spreadsheet_id": spreadsheet_id,
            }
        )
        logger.info("Crew completed successfully.")
        return {
            "status": "success",
            "result": str(result),
        }
    except Exception as exc:
        logger.error("Crew execution failed: %s", exc, exc_info=True)
        return {
            "status": "error",
            "error": str(exc),
        }
