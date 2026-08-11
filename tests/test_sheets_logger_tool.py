"""Tests for SheetsLoggerTool."""

import json
import os
from unittest.mock import MagicMock, patch, ANY

import pytest

from src.tools.sheets_logger_tool import SheetsLoggerTool


@pytest.fixture
def tool():
    """Create a SheetsLoggerTool instance."""
    return SheetsLoggerTool()


SAMPLE_ITEMS = json.dumps([
    {
        "headline": "Major AI Breakthrough",
        "summary": "Researchers achieved a significant breakthrough.",
        "source_url": "https://example.com/1",
    },
    {
        "headline": "New Crypto Regulation",
        "summary": "Regulators announce new rules.",
        "source_url": "https://example.com/2",
    },
])

SPREADSHEET_ID = "test-spreadsheet-id-123"


class TestSheetsLoggerToolHappyPath:
    """Happy path tests for SheetsLoggerTool."""

    @patch("src.tools.sheets_logger_tool.build")
    @patch("src.tools.sheets_logger_tool._get_credentials")
    def test_appends_rows_successfully(self, mock_get_creds, mock_build, tool):
        """Should append rows to Google Sheets via the API."""
        mock_creds = MagicMock()
        mock_get_creds.return_value = mock_creds

        # Build mock chain: service.spreadsheets().values().append().execute()
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        mock_sheet = mock_service.spreadsheets.return_value
        mock_values = mock_sheet.values.return_value
        mock_append = mock_values.append.return_value
        mock_append.execute.return_value = {
            "updates": {"updatedRows": 2}
        }

        result = tool._run(items=SAMPLE_ITEMS, spreadsheet_id=SPREADSHEET_ID)

        assert "Successfully logged 2 rows" in result
        mock_values.append.assert_called_once()

        # Verify the append call parameters
        call_kwargs = mock_values.append.call_args[1]
        assert call_kwargs["spreadsheetId"] == SPREADSHEET_ID
        assert call_kwargs["range"] == "Sheet1!A:D"
        assert call_kwargs["valueInputOption"] == "USER_ENTERED"
        assert call_kwargs["insertDataOption"] == "INSERT_ROWS"

        # Verify row content
        rows = call_kwargs["body"]["values"]
        assert len(rows) == 2
        assert rows[0][1] == "Major AI Breakthrough"
        assert rows[0][2] == "Researchers achieved a significant breakthrough."
        assert rows[0][3] == "https://example.com/1"
        # First column should be a date string
        assert "UTC" in rows[0][0]

    @patch("src.tools.sheets_logger_tool.build")
    @patch("src.tools.sheets_logger_tool._get_credentials")
    def test_uses_append_not_update(self, mock_get_creds, mock_build, tool):
        """Should use append() (not update()) to avoid overwriting existing data."""
        mock_get_creds.return_value = MagicMock()
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        mock_sheet = mock_service.spreadsheets.return_value
        mock_values = mock_sheet.values.return_value
        mock_values.append.return_value.execute.return_value = {
            "updates": {"updatedRows": 2}
        }

        tool._run(items=SAMPLE_ITEMS, spreadsheet_id=SPREADSHEET_ID)

        # append was called
        mock_values.append.assert_called_once()
        # update was NOT called
        mock_values.update.assert_not_called()


class TestSheetsLoggerToolErrorPaths:
    """Error path tests for SheetsLoggerTool."""

    @patch("src.tools.sheets_logger_tool._get_credentials")
    def test_returns_error_when_no_credentials(self, mock_get_creds, tool):
        """Should return an error when no credentials are available."""
        mock_get_creds.return_value = None

        result = tool._run(items=SAMPLE_ITEMS, spreadsheet_id=SPREADSHEET_ID)

        assert "Error" in result
        assert "authenticate" in result.lower()

    @patch("src.tools.sheets_logger_tool.build")
    @patch("src.tools.sheets_logger_tool._get_credentials")
    def test_handles_sheets_api_error(self, mock_get_creds, mock_build, tool):
        """Should handle Google Sheets API errors without crashing."""
        mock_get_creds.return_value = MagicMock()
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        mock_sheet = mock_service.spreadsheets.return_value
        mock_values = mock_sheet.values.return_value
        mock_values.append.return_value.execute.side_effect = Exception(
            "Permission denied"
        )

        result = tool._run(items=SAMPLE_ITEMS, spreadsheet_id=SPREADSHEET_ID)

        assert "error" in result.lower()
        assert "Permission denied" in result

    def test_handles_invalid_items_json(self, tool):
        """Should return an error on invalid JSON input."""
        result = tool._run(items="not json {{{", spreadsheet_id=SPREADSHEET_ID)

        assert "Error" in result

    def test_handles_empty_items(self, tool):
        """Should return a message when there are no items to log."""
        result = tool._run(items="[]", spreadsheet_id=SPREADSHEET_ID)

        assert "No items" in result
