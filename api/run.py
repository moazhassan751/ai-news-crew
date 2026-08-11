"""Vercel serverless function entrypoint for the AI News Automation Bot.

Triggered by Vercel Cron (GET /api/run) with CRON_SECRET auth.
"""

import json
import logging
import os
import signal
import sys
import time

# Ensure the project root is on the Python path so `src.*` imports work
# when Vercel runs this file from the project root.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Vercel's max function duration (seconds) — leave a 30s buffer for cleanup
MAX_DURATION = int(os.environ.get("MAX_CREW_DURATION", "260"))


class TimeoutError(Exception):
    """Raised when the crew run exceeds the allowed duration."""
    pass


def _timeout_handler(signum, frame):
    raise TimeoutError(
        f"Crew run exceeded {MAX_DURATION}s timeout. "
        "Consider reducing NEWS_TOPICS count or NEWS_NUM_RESULTS, "
        "or split topics across multiple cron endpoints."
    )


def handler(request):
    """Vercel serverless function handler.

    Authenticates via CRON_SECRET, runs the news crew, and returns JSON status.
    """
    # ── Auth: verify CRON_SECRET ───────────────────────────────────────────
    cron_secret = os.environ.get("CRON_SECRET")
    if cron_secret:
        auth_header = request.headers.get("Authorization", "")
        expected = f"Bearer {cron_secret}"
        if auth_header != expected:
            logger.warning("Unauthorized request — invalid or missing CRON_SECRET.")
            return json.dumps({"error": "Unauthorized"}), 401, {
                "Content-Type": "application/json"
            }
    else:
        logger.warning(
            "CRON_SECRET is not set — endpoint is unprotected! "
            "Set CRON_SECRET in your Vercel environment variables."
        )

    # ── Timeout guard ──────────────────────────────────────────────────────
    # Note: signal.SIGALRM is Unix-only. On Windows (local dev), we skip it.
    use_timeout = hasattr(signal, "SIGALRM")
    if use_timeout:
        signal.signal(signal.SIGALRM, _timeout_handler)
        signal.alarm(MAX_DURATION)

    start_time = time.time()

    try:
        from src.crew import run_crew

        logger.info("🚀 Cron-triggered crew run starting...")
        result = run_crew()
        elapsed = round(time.time() - start_time, 1)

        if use_timeout:
            signal.alarm(0)  # Cancel the alarm

        response = {
            "status": result.get("status", "unknown"),
            "elapsed_seconds": elapsed,
            "result": result.get("result", ""),
        }
        if result.get("error"):
            response["error"] = result["error"]

        status_code = 200 if result["status"] == "success" else 500
        logger.info("Crew run completed in %.1fs — status: %s", elapsed, result["status"])

        return json.dumps(response), status_code, {
            "Content-Type": "application/json"
        }

    except TimeoutError as exc:
        elapsed = round(time.time() - start_time, 1)
        logger.error("Crew run timed out after %.1fs: %s", elapsed, exc)
        return json.dumps({
            "status": "timeout",
            "elapsed_seconds": elapsed,
            "error": str(exc),
        }), 504, {"Content-Type": "application/json"}

    except Exception as exc:
        elapsed = round(time.time() - start_time, 1)
        if use_timeout:
            signal.alarm(0)
        logger.error("Crew run failed after %.1fs: %s", elapsed, exc, exc_info=True)
        return json.dumps({
            "status": "error",
            "elapsed_seconds": elapsed,
            "error": str(exc),
        }), 500, {"Content-Type": "application/json"}
