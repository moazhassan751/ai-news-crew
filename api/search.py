"""Vercel serverless function for live news search.

Handles GET /api/search?topic=<topic>.
Runs NewsFetcherTool and SummarizerTool directly.
"""

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Ensure the project root is on the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.tools.news_fetcher_tool import NewsFetcherTool
from src.tools.summarizer_tool import SummarizerTool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Simple in-memory rate limit: 5 requests per minute per IP
# Note: Vercel serverless functions are stateless across instances.
# This only rate limits within a single warm container instance.
RATE_LIMIT_WINDOW = 60
MAX_REQUESTS = 5
_rate_limits = {}

def is_rate_limited(client_ip):
    now = time.time()
    if client_ip not in _rate_limits:
        _rate_limits[client_ip] = []
    
    # Filter timestamps within the window
    _rate_limits[client_ip] = [ts for ts in _rate_limits[client_ip] if now - ts < RATE_LIMIT_WINDOW]
    
    if len(_rate_limits[client_ip]) >= MAX_REQUESTS:
        return True
    
    _rate_limits[client_ip].append(now)
    return False

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # ── Rate Limiting ───────────────────────────────────────────────
        client_ip = self.headers.get("x-forwarded-for", self.client_address[0]).split(",")[0].strip()
        if is_rate_limited(client_ip):
            self.send_response(429)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "error": "Too Many Requests",
                "message": "You have exceeded the limit of 5 searches per minute. Please try again later."
            }).encode('utf-8'))
            return

        # ── Parse Topic ────────────────────────────────────────────────
        query_components = parse_qs(urlparse(self.path).query)
        topic = query_components.get('topic', [''])[0].strip()
        
        if not topic:
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Missing 'topic' parameter."}).encode('utf-8'))
            return
            
        # Cap topic length to prevent abuse
        if len(topic) > 100:
            topic = topic[:100]

        logger.info("Handling live search request for topic: '%s' from IP: %s", topic, client_ip)

        # ── Run Tools ──────────────────────────────────────────────────
        try:
            # 1. Fetch
            fetcher = NewsFetcherTool()
            articles = fetcher._run(topic=topic, num_results=8)
            
            if not articles:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "topic": topic,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "items": []
                }).encode('utf-8'))
                return

            # 2. Summarize
            summarizer = SummarizerTool()
            # Pass as JSON string because the tool expects a string initially
            summarized_json = summarizer._run(articles=json.dumps(articles))
            summarized_items = json.loads(summarized_json)

            # ── Response ──────────────────────────────────────────────────
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store, max-age=0')
            self.end_headers()
            
            response = {
                "topic": topic,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "items": summarized_items
            }
            self.wfile.write(json.dumps(response).encode('utf-8'))
            
        except Exception as exc:
            logger.error("Error during live search: %s", exc, exc_info=True)
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Internal server error."}).encode('utf-8'))
