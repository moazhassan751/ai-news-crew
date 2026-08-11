"""Local CLI entrypoint for the AI News Automation Bot.

Usage:
    python -m src.main
"""

import logging
import sys
import os
from pathlib import Path

from dotenv import load_dotenv


def main():
    """Run the news automation crew locally."""
    # Load environment variables from .env file
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger = logging.getLogger(__name__)

    # Validate required env vars
    required_vars = ["SERPER_API_KEY"]
    missing = [v for v in required_vars if not os.environ.get(v)]
    if not (os.environ.get("GROQ_API_KEY") or os.environ.get("CEREBRAS_API_KEY")):
        missing.append("GROQ_API_KEY or CEREBRAS_API_KEY")
    if missing:
        logger.error(
            "Missing required environment variables: %s. "
            "Copy .env.example to .env and fill in your keys.",
            ", ".join(missing),
        )
        sys.exit(1)

    # Optional vars — warn if missing
    optional_vars = {
        "SLACK_BOT_TOKEN": "Slack posting will fail",
        "SLACK_CHANNEL_ID": "Slack posting will fail",
        "GOOGLE_SHEETS_SPREADSHEET_ID": "Sheets logging will fail",
    }
    for var, consequence in optional_vars.items():
        if not os.environ.get(var):
            logger.warning("Optional env var %s is not set — %s.", var, consequence)

    has_sheets_auth = (
        os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
        or os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    )
    if not has_sheets_auth:
        logger.warning(
            "No Google service account configured — Sheets logging will fail. "
            "Set GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SERVICE_ACCOUNT_JSON."
        )

    logger.info("=" * 60)
    logger.info("🚀 AI News Automation Bot — Starting crew...")
    logger.info("=" * 60)
    logger.info("Topics: %s", os.environ.get("NEWS_TOPICS", "AI,tech,finance,crypto"))

    # Import here to avoid circular imports and allow env vars to be loaded first
    from src.crew import run_crew

    result = run_crew()

    logger.info("=" * 60)
    if result["status"] == "success":
        logger.info("✅ Crew completed successfully!")
        logger.info("Result: %s", result.get("result", ""))
    else:
        logger.error("❌ Crew failed!")
        logger.error("Error: %s", result.get("error", ""))
        sys.exit(1)

    logger.info("=" * 60)


if __name__ == "__main__":
    main()
