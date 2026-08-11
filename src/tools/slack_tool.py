"""SlackBotTool — posts formatted news summaries to a Slack channel."""

import json
import logging
import os
from typing import Any, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)


class SlackBotInput(BaseModel):
    """Input schema for SlackBotTool."""

    channel: str = Field(
        ...,
        description="The Slack channel ID to post to (e.g. 'C01ABCDEF').",
    )
    items: str = Field(
        ...,
        description=(
            "A JSON string representing a list of summary dicts, each with keys: "
            "headline, summary, source_url. This is the output from the News "
            "Summarizer tool."
        ),
    )


class SlackBotTool(BaseTool):
    """Posts a batch of news summaries to a Slack channel using Block Kit
    formatting via the chat.postMessage API."""

    name: str = "Slack Publisher"
    description: str = (
        "Posts formatted news summaries to a specified Slack channel. Takes a "
        "channel ID and a JSON string of summary items (headline, summary, "
        "source_url). Formats each story using Slack Block Kit with bold "
        "headlines, summary text, and clickable source links. All stories are "
        "batched into a single message."
    )
    args_schema: Type[BaseModel] = SlackBotInput

    def _run(self, channel: str, items: str) -> str:
        """Post summaries to Slack."""
        token = os.environ.get("SLACK_BOT_TOKEN")
        if not token:
            logger.error("SLACK_BOT_TOKEN environment variable is not set.")
            return "Error: SLACK_BOT_TOKEN not set."

        # Parse items
        try:
            item_list = json.loads(items) if isinstance(items, str) else items
        except (json.JSONDecodeError, TypeError) as exc:
            logger.error("Failed to parse items input: %s", exc)
            return f"Error: Invalid items input — {exc}"

        if not item_list:
            logger.warning("No items to post to Slack.")
            return "No items to post."

        # Build Block Kit blocks
        blocks: list[dict[str, Any]] = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "📰 AI News Digest",
                    "emoji": True,
                },
            },
            {"type": "divider"},
        ]

        for item in item_list:
            headline = item.get("headline", "Untitled")
            summary = item.get("summary", "")
            source_url = item.get("source_url", "")

            # Story block: bold headline + summary + source link
            text_parts = [f"*{headline}*"]
            if summary:
                text_parts.append(summary)
            if source_url:
                text_parts.append(f"<{source_url}|Read more →>")

            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "\n".join(text_parts),
                    },
                }
            )
            blocks.append({"type": "divider"})

        # Slack Block Kit limit: 50 blocks per message
        # Truncate if needed (header + divider + 2 blocks per story)
        if len(blocks) > 50:
            blocks = blocks[:49]
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "_… more stories truncated due to Slack limits._",
                    },
                }
            )

        client = WebClient(token=token)

        try:
            response = client.chat_postMessage(
                channel=channel,
                text="📰 AI News Digest",  # Fallback for notifications
                blocks=blocks,
            )
            logger.info(
                "Posted %d stories to Slack channel %s (ts: %s).",
                len(item_list),
                channel,
                response.get("ts", "unknown"),
            )
            return f"Successfully posted {len(item_list)} stories to #{channel}."
        except SlackApiError as exc:
            logger.error(
                "Slack API error posting to channel %s: %s",
                channel,
                exc.response.get("error", str(exc)),
            )
            return f"Slack API error: {exc.response.get('error', str(exc))}"
        except Exception as exc:
            logger.error("Unexpected error posting to Slack: %s", exc)
            return f"Unexpected error: {exc}"
