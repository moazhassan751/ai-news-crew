"""Vercel serverless function to read recent news from Google Sheets.

Handles GET /api/news.
Reads the last 50 rows from the configured Google Sheet.
"""

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler

# Ensure the project root is on the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from googleapiclient.discovery import build
from src.tools.sheets_logger_tool import _get_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            spreadsheet_id = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID")
            if not spreadsheet_id:
                raise ValueError("GOOGLE_SHEETS_SPREADSHEET_ID is missing.")

            credentials = _get_credentials()
            if not credentials:
                raise ValueError("Google Sheets credentials could not be loaded.")

            service = build("sheets", "v4", credentials=credentials)
            sheet = service.spreadsheets()

            # Read the last 50 rows, assuming Sheet1!A:D
            # Note: We fetch more than 50 rows to ensure we get the latest if we append to the bottom.
            # A better approach is to fetch all and slice, or fetch a large range.
            # For simplicity, we fetch a large range and take the last 50.
            result = sheet.values().get(
                spreadsheetId=spreadsheet_id,
                range="Sheet1!A:D",
            ).execute()
            
            values = result.get('values', [])
            
            # Skip header if it exists (assuming first row is Date, Headline, Summary, Source URL)
            if values and values[0] and values[0][0].lower() == "date":
                values = values[1:]
                
            # Take the last 50 rows and reverse them so the most recent is first
            recent_rows = values[-50:]
            recent_rows.reverse()
            
            items = []
            for row in recent_rows:
                # Pad row to 4 columns in case of empty cells at the end
                row += [""] * (4 - len(row))
                items.append({
                    "date": row[0],
                    "headline": row[1],
                    "summary": row[2],
                    "source_url": row[3]
                })

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            # Cache for 60 seconds to protect Sheets API quota
            self.send_header('Cache-Control', 's-maxage=60, stale-while-revalidate=30')
            self.end_headers()
            
            self.wfile.write(json.dumps(items).encode('utf-8'))
            
        except Exception as exc:
            logger.error("Error reading from Google Sheets: %s", exc, exc_info=True)
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Failed to fetch recent news."}).encode('utf-8'))
