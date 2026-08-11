"""SheetsLoggerTool — logs news summaries to Google Sheets via service account."""

import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from typing import Any, Type

from google.oauth2 import service_account
from googleapiclient.discovery import build
from pydantic import BaseModel, Field

try:
    from crewai.tools import BaseTool
except ImportError:
    BaseTool = object  # Fallback for Vercel API which doesn't install crewai

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsLoggerInput(BaseModel):
    """Input schema for SheetsLoggerTool."""

    items: str = Field(
        ...,
        description=(
            "A JSON string representing a list of summary dicts, each with keys: "
            "headline, summary, source_url. This is the output from the News "
            "Summarizer tool."
        ),
    )
    spreadsheet_id: str = Field(
        ...,
        description="The Google Sheets spreadsheet ID to log data to.",
    )


def _get_credentials() -> service_account.Credentials | None:
    """Load Google service account credentials from file or env var.

    Supports two modes:
    1. GOOGLE_SERVICE_ACCOUNT_FILE — path to a JSON key file (local dev).
    2. GOOGLE_SERVICE_ACCOUNT_JSON — raw JSON content (Vercel / serverless).
    """
    # Option 1: File path
    sa_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if sa_file and os.path.isfile(sa_file):
        try:
            return service_account.Credentials.from_service_account_file(
                sa_file, scopes=SCOPES
            )
        except Exception as exc:
            logger.error("Failed to load credentials from file '%s': %s", sa_file, exc)
            return None

    # Option 2: Raw JSON in env var
    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if sa_json:
        try:
            sa_info = json.loads(sa_json)
            return service_account.Credentials.from_service_account_info(
                sa_info, scopes=SCOPES
            )
        except Exception as exc:
            logger.error("Failed to load credentials from GOOGLE_SERVICE_ACCOUNT_JSON: %s", exc)
            return None

    logger.error(
        "No Google service account credentials found. Set either "
        "GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SERVICE_ACCOUNT_JSON."
    )
    return None


class SheetsLoggerTool(BaseTool):
    """Appends news summary rows to a Google Sheet using the Sheets API.
    Each row contains: Date, Headline, Summary, Source URL."""

    name: str = "Sheets Logger"
    description: str = (
        "Logs news summaries to a Google Sheet. Takes a JSON string of summary "
        "items (headline, summary, source_url) and a spreadsheet ID. Appends "
        "each item as a row with columns: Date, Headline, Summary, Source URL. "
        "Uses Google Sheets API with service account authentication."
    )
    args_schema: Type[BaseModel] = SheetsLoggerInput

    def _run(self, items: str, spreadsheet_id: str) -> str:
        """Append summary rows to Google Sheets."""
        # Parse items
        try:
            item_list = json.loads(items) if isinstance(items, str) else items
        except (json.JSONDecodeError, TypeError) as exc:
            logger.error("Failed to parse items input: %s", exc)
            return f"Error: Invalid items input — {exc}"

        if not item_list:
            logger.warning("No items to log to Sheets.")
            return "No items to log."

        # Authenticate
        credentials = _get_credentials()
        if credentials is None:
            return "Error: Could not authenticate with Google Sheets."

        try:
            service = build("sheets", "v4", credentials=credentials)
            sheet = service.spreadsheets()

            # Build rows: Date, Headline, Summary, Source URL
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            rows = []
            for item in item_list:
                rows.append([
                    now,
                    item.get("headline", ""),
                    item.get("summary", ""),
                    item.get("source_url", ""),
                ])

            body = {"values": rows}
            result = sheet.values().append(
                spreadsheetId=spreadsheet_id,
                range="Sheet1!A:D",
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body=body,
            ).execute()

            updated = result.get("updates", {}).get("updatedRows", len(rows))
            logger.info("Appended %d rows to spreadsheet %s.", updated, spreadsheet_id)
            return f"Successfully logged {updated} rows to Google Sheets."

        except Exception as exc:
            logger.error("Google Sheets API error: %s", exc)
            return f"Sheets API error: {exc}"
