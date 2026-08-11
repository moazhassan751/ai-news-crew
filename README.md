# AI News Automation Bot

A multi-agent "autonomous newsroom assistant" built with **CrewAI**. A crew of AI agents fetches the latest trending news on chosen topics, summarizes it, posts it to a Slack channel, and logs it to Google Sheets — all running hands-free on a schedule via Vercel Cron.

## Architecture

```
GitHub Actions (Cron)
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  News Researcher│────▶│  News Summarizer  │────▶│  News Publisher  │
│  (SerperDev API)│     │  (Cerebras LLM)   │     │  (Slack + Sheets)│
└─────────────────┘     └──────────────────┘     └─────────────────┘

Vercel (Next.js Dashboard + Python API)
┌──────────────────┐     ┌─────────────────┐
│ Live Search API  │────▶│ Dashboard UI    │◀──── Google Sheets
│ (Fetch+Summarize)│     │ (Recent Runs)   │
└──────────────────┘     └─────────────────┘
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Multi-agent orchestration | CrewAI |
| Frontend Dashboard | Next.js (App Router) |
| News search | Serper.dev API |
| LLM (summarization/agents)| Cerebras API (Z.ai GLM 4.7 / Groq fallback) |
| Chat notifications | Slack SDK (`chat.postMessage`) |
| Structured logging/DB | Google Sheets API (service account) |
| Deployment & scheduling | GitHub Actions (Cron) + Vercel (Dashboard) |

## Setup

### Prerequisites

- Python 3.11+
- A Vercel account (for deployment)
- API keys for all services (see below)

### 1. Clone & Install

```bash
git clone <your-repo-url>
cd ai-news-bot
pip install -r requirements.txt
cp .env.example .env
```

### 2. Get API Keys

#### Serper.dev (News Search)
1. Go to [serper.dev](https://serper.dev) and create an account.
2. Navigate to **Dashboard → API Key**.
3. Copy the key and set `SERPER_API_KEY` in `.env`.

#### Groq (LLM)
1. Go to [console.groq.com](https://console.groq.com) and create an account.
2. Navigate to **API Keys → Create API Key**.
3. Copy the key and set `GROQ_API_KEY` in `.env`.

#### Slack Bot Token
1. Go to [api.slack.com/apps](https://api.slack.com/apps) and click **Create New App → From scratch**.
2. Name it (e.g., "AI News Bot") and select your workspace.
3. Go to **OAuth & Permissions** and add the Bot Token Scope: **`chat:write`**.
4. Click **Install to Workspace** and authorize.
5. Copy the **Bot User OAuth Token** (starts with `xoxb-`) → set `SLACK_BOT_TOKEN` in `.env`.
6. **Invite the bot** to the target channel: in Slack, go to the channel and type `/invite @AI News Bot`.
7. Get the **Channel ID**: right-click the channel name → "View channel details" → copy the Channel ID at the bottom → set `SLACK_CHANNEL_ID` in `.env`.

#### Google Sheets (Service Account)
1. Go to [console.cloud.google.com](https://console.cloud.google.com).
2. Create a new project (or select an existing one).
3. Enable the **Google Sheets API**: go to **APIs & Services → Library** → search "Google Sheets API" → Enable.
4. Create a **Service Account**: go to **APIs & Services → Credentials → Create Credentials → Service Account**.
5. Name it (e.g., "ai-news-bot") and click **Done**.
6. Click on the service account → **Keys → Add Key → Create New Key → JSON** → download the file.
7. For **local dev**: save the JSON file somewhere and set `GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/keyfile.json` in `.env`.
8. For **Vercel**: copy the entire JSON content and set `GOOGLE_SERVICE_ACCOUNT_JSON` in Vercel environment variables.
9. **Create a Google Sheet** and copy the spreadsheet ID from the URL (`https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`) → set `GOOGLE_SHEETS_SPREADSHEET_ID` in `.env`.
10. **Share the Sheet** with the service account email (found in the JSON key file as `client_email`) — give it **Editor** access.

### 3. Configure Topics

Set `NEWS_TOPICS` in `.env` to a comma-separated list of topics:

```
NEWS_TOPICS=AI,tech,finance,crypto
```

## Local Run

```bash
python -m src.main
```

This loads your `.env` file, validates credentials, and runs the full crew end-to-end: fetch → summarize → publish to Slack + log to Sheets.

## Deployment (Split Architecture)

Because the full multi-agent CrewAI pipeline takes several minutes to run, we use a split architecture:

### 1. GitHub Actions (Automated Cron Job)
The heavy lifting (fetching, summarizing, Slack posting, Sheet logging) is handled by GitHub Actions running on a schedule.
1. Go to your GitHub repository **Settings → Secrets and variables → Actions**.
2. Add the following repository secrets:
   - `CEREBRAS_API_KEY`
   - `GROQ_API_KEY`
   - `SERPER_API_KEY`
   - `SLACK_BOT_TOKEN`
   - `SLACK_CHANNEL_ID`
   - `GOOGLE_SERVICE_ACCOUNT_JSON` (the raw JSON content)
   - `GOOGLE_SHEETS_SPREADSHEET_ID`
3. The job will automatically run every day at 08:00 UTC, or you can trigger it manually via the Actions tab (`workflow_dispatch`).

### 2. Vercel (Dashboard & Live Search)
The Next.js dashboard and lightweight, fast Python API routes (`/api/search` and `/api/news`) are deployed to Vercel.
1. Install Vercel CLI: `npm install -g vercel`
2. Run `vercel` in the project root to deploy.
3. In the Vercel dashboard, add the environment variables needed for the dashboard:
   - `CEREBRAS_API_KEY`
   - `GROQ_API_KEY`
   - `SERPER_API_KEY`
   - `GOOGLE_SERVICE_ACCOUNT_JSON`
   - `GOOGLE_SHEETS_SPREADSHEET_ID`
4. Run `vercel --prod` to deploy to production.


## Running Tests

```bash
python -m pytest tests/ -v
```

All tests use mocked external calls — no live API keys required.

## Project Structure

```
ai-news-bot/
├── api/
│   └── run.py                 # Vercel serverless entrypoint
├── src/
│   ├── __init__.py
│   ├── crew.py                # CrewAI crew definition
│   ├── main.py                # Local CLI entrypoint
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── news_fetcher_tool.py
│   │   ├── summarizer_tool.py
│   │   ├── slack_tool.py
│   │   └── sheets_logger_tool.py
│   └── config/
│       ├── agents.yaml
│       └── tasks.yaml
├── tests/
│   ├── __init__.py
│   ├── test_news_fetcher_tool.py
│   ├── test_summarizer_tool.py
│   ├── test_slack_tool.py
│   └── test_sheets_logger_tool.py
├── .env.example
├── requirements.txt
├── vercel.json
├── DECISIONS.md
└── README.md
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | ✅ | Groq API key for LLM calls |
| `SERPER_API_KEY` | ✅ | Serper.dev API key for news search |
| `SLACK_BOT_TOKEN` | ✅ | Slack bot token (xoxb-...) |
| `SLACK_CHANNEL_ID` | ✅ | Target Slack channel ID |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | One of these | Path to service account JSON key (local dev) |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | One of these | Raw JSON content of service account key (Vercel) |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | ✅ | Target Google Sheet ID |
| `NEWS_TOPICS` | Optional | Comma-separated topics (default: `AI,tech,finance,crypto`) |
| `CRON_SECRET` | ✅ (Vercel) | Secret for authenticating cron requests |
| `GROQ_MODEL` | Optional | Groq model name (default: `llama-3.3-70b-versatile`) |
| `NEWS_NUM_RESULTS` | Optional | Results per topic (default: `5`) |
| `MAX_CREW_DURATION` | Optional | Timeout in seconds (default: `260`) |
