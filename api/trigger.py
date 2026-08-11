from http.server import BaseHTTPRequestHandler
import json
import os
import requests
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()

        github_token = os.environ.get("GITHUB_TOKEN")
        if not github_token:
            logger.error("Missing GITHUB_TOKEN environment variable")
            self.wfile.write(json.dumps({
                "success": False,
                "error": "Server configuration error: GITHUB_TOKEN is not set."
            }).encode('utf-8'))
            return

        # GitHub API details
        repo_owner = "moazhassan751"
        repo_name = "ai-news-crew"
        workflow_id = "run-news-bot.yml"
        branch = "main"

        url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/actions/workflows/{workflow_id}/dispatches"
        
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "Authorization": f"token {github_token}",
        }
        
        payload = {
            "ref": branch
        }

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            
            # GitHub returns 204 No Content on success
            if response.status_code == 204:
                logger.info("Successfully triggered GitHub Action workflow.")
                self.wfile.write(json.dumps({
                    "success": True,
                    "message": "Workflow triggered successfully."
                }).encode('utf-8'))
            else:
                logger.error(f"GitHub API Error: {response.status_code} - {response.text}")
                self.wfile.write(json.dumps({
                    "success": False,
                    "error": f"Failed to trigger workflow. GitHub responded with {response.status_code}"
                }).encode('utf-8'))

        except requests.RequestException as e:
            logger.error(f"Network error calling GitHub API: {e}")
            self.wfile.write(json.dumps({
                "success": False,
                "error": str(e)
            }).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
