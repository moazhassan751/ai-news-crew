# Decisions Log

This document records judgment calls made during the build of the AI News Automation Bot.

## 1. LLM Integration Strategy

**Decision**: Use CrewAI's native `LLM` class with `groq/llama-3.3-70b-versatile` for agents, with a runtime patch for LiteLLM to handle strict API requirements.

**Rationale**: CrewAI integrates Groq natively via LiteLLM. However, Groq's API is exceptionally strict and rejects undocumented fields in the payload (specifically `cache_breakpoint` which LiteLLM injects for Anthropic caching). We introduced a monkey-patch in `crew.py` that wraps `litellm.completion` to scrub `cache_breakpoint` from the `messages` array before the request hits Groq. This ensures stability without modifying upstream CrewAI/LiteLLM code.

## 2. Slack Message Batching

**Decision**: All stories from a single crew run are batched into ONE Slack message using Block Kit formatting.

**Rationale**: Sending one message per story would flood the channel (potentially 20+ messages per run with 4 topics × 5 results). A single digest-style message is more readable and professional. Block Kit provides rich formatting (bold headlines, dividers, clickable links) within a single message. Slack's 50-block limit is handled with truncation + a "more stories truncated" notice.

## 3. Sequential Process (not Hierarchical)

**Decision**: Use `Process.sequential` for the crew.

**Rationale**: The workflow is inherently sequential — you can't summarize before fetching, and you can't publish before summarizing. A hierarchical process with a manager agent would add unnecessary overhead and LLM calls for a workflow with no parallelizable branches. Sequential is simpler, cheaper, and faster.

## 4. Default Topics

**Decision**: Default to `AI,tech,finance,crypto`.

**Rationale**: These represent a broad but focused set of rapidly-changing domains where daily/6-hourly news updates are most valuable. They're configurable via the `NEWS_TOPICS` env var.

## 5. Default Number of Results

**Decision**: Default to 3 results per topic, and enforce a hard cap in the fetcher tool.

**Rationale**: Serper's `/news` endpoint ignores the `num` parameter and always returns 16-20 articles. With 4 topics, passing ~80 articles to the LLM (for summarization or tool execution) exceeded Groq's max tool output generation size, causing `tool_use_failed` errors. We added a hard cap (`articles[:num_results]`) in the `NewsFetcherTool` to enforce the limit, and lowered the default to 3 (max 12 articles total) to guarantee stability. Configurable via `NEWS_NUM_RESULTS` env var.

## 6. Google Sheets Auth: Dual Mode

**Decision**: Support both `GOOGLE_SERVICE_ACCOUNT_FILE` (file path) and `GOOGLE_SERVICE_ACCOUNT_JSON` (raw JSON in env var).

**Rationale**: Vercel serverless functions can't easily ship secret files — the standard pattern is to store the entire JSON key as an environment variable. But for local development, a file path is more convenient. Supporting both makes the tool work seamlessly in both environments without code changes.

## 7. Slack API: `chat.postMessage` over Incoming Webhooks

**Decision**: Use `slack_sdk.WebClient.chat_postMessage` with a bot token.

**Rationale**: Per Slack's own docs, `chat.postMessage` is recommended over incoming webhooks when you need configurable channels, Block Kit formatting, or potential future features like threading. It's slightly more setup (creating a Slack app vs. just adding a webhook URL) but much more flexible and maintainable.

## 8. Tool Input/Output as JSON Strings

**Decision**: The SummarizerTool, SlackBotTool, and SheetsLoggerTool accept their list inputs as JSON strings (not native Python lists).

**Rationale**: In CrewAI, tool inputs pass through the LLM agent, which generates them as text. The agent produces JSON strings, not Python objects. Accepting strings and parsing internally (with error handling) is more robust than relying on the LLM to produce perfectly-typed Python objects. Each tool validates and parses the JSON with clear error messages on failure.

## 9. Timeout Guard: SIGALRM with Windows Fallback

**Decision**: Use `signal.SIGALRM` on Unix for the timeout guard in the Vercel function, with a graceful skip on Windows.

**Rationale**: Vercel's Python runtime runs on Linux, where `SIGALRM` is available. For local development on Windows (where `SIGALRM` doesn't exist), the timeout guard is simply skipped — local runs aren't subject to Vercel's 300s limit anyway. This avoids adding a threading-based timeout that would complicate the code.

## 10. CRON_SECRET: Soft Requirement

**Decision**: If `CRON_SECRET` is not set, the endpoint logs a warning but still processes the request.

**Rationale**: During initial setup and testing, requiring a secret would be friction. The warning ensures the operator knows the endpoint is unprotected. In production on Vercel, `CRON_SECRET` should always be set — Vercel automatically sends it as an `Authorization: Bearer` header on cron invocations.

## 11. CrewAI Version

**Decision**: Pin to `crewai>=0.86.0` (latest stable at build time).

**Rationale**: CrewAI is evolving rapidly. Using a minimum version pin ensures compatibility with the `@CrewBase` decorator pattern and YAML config loading while allowing minor updates. Major version changes should be tested before upgrading.

## 12. Split Architecture: GitHub Actions + Vercel Next.js

**Decision**: Migrate from Vercel-only (Cron + Python Serverless) to a split architecture: GitHub Actions (Cron) + Vercel Next.js (Dashboard & Live Search API).

**Rationale**: The full CrewAI pipeline execution time grew to several minutes due to LLM processing times and multiple agent steps. Vercel's free tier caps serverless functions at 60 seconds (10s for Hobby), causing the cron job to time out. By splitting the architecture, GitHub Actions handles the long-running cron job without strict timeouts, while Vercel hosts a fast Next.js dashboard and lightweight, single-step Python API endpoints (`/api/search`, `/api/news`) that easily fit within Vercel's limits.
