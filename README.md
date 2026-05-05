# Upwork Writing Bot

Automated Upwork writing job pipeline powered by Claude Code Routines.

## Architecture

```
┌──────────────────────────────────┐     ┌──────────────────────────┐
│  ROUTINE (Anthropic Cloud)       │     │  LOCAL SCRIPT (your PC)  │
│  Runs every hour via schedule    │     │  Runs 24/7               │
│                                  │     │                          │
│  1. Fetch Upwork RSS feeds       │     │  1. Telegram bot         │
│  2. Filter jobs (budget/keyword) │     │     (listens for taps)   │
│  3. Claude writes proposals      │     │  2. Playwright           │
│  4. Send Telegram notifications  │     │     (semi-auto submit)   │
│  5. Track seen jobs              │     │  3. SQLite state         │
└──────────────────────────────────┘     └──────────────────────────┘
```

No Anthropic API key needed in your code — the Routine IS Claude.

## How It Works

1. **Cloud Routine** scans Upwork RSS every hour, filters jobs, writes proposals
2. **Telegram notification** arrives with job + proposal + Approve/Reject buttons
3. **You tap Approve** → Local script opens Upwork proposal page via Playwright
4. **You click Submit** on Upwork, then confirm in Telegram
5. **Client accepts** → You type `/accepted <job_id>` in Telegram
6. **Trigger deliverable Routine** → Claude writes the content
7. **Telegram preview** → Approve/Reject the deliverable
8. **You tap Approve** → Playwright opens delivery page
9. **You click Submit** → Done

Your only actions: two taps per job + two clicks on Upwork.

## Setup

### 1. Local Script

```bash
# Install
pip install -e ".[dev]"
playwright install chromium

# Configure
cp .env.example .env
# Edit .env with your Telegram bot token + chat ID

# Run
python -m upworkbot
```

### 2. Create Telegram Bot

1. Message [@BotFather](https://t.me/BotFather) on Telegram
2. `/newbot` → follow prompts → get token
3. Message [@userinfobot](https://t.me/userinfobot) to get your chat ID
4. Add both to `.env`

### 3. Set Up Routines

Schedule the scan Routine to run every hour:

```bash
claude schedule create \
  --name "upwork-scanner" \
  --schedule "0 * * * *" \
  --prompt-file routine/scan_and_propose.md \
  --env TELEGRAM_BOT_TOKEN=your-token \
  --env TELEGRAM_CHAT_ID=your-chat-id
```

For deliverable generation (trigger manually after client accepts):

```bash
claude schedule create \
  --name "write-deliverable" \
  --prompt-file routine/write_deliverable.md \
  --env TELEGRAM_BOT_TOKEN=your-token \
  --env TELEGRAM_CHAT_ID=your-chat-id \
  --env JOB_ID=<job-id> \
  --env JOB_TITLE="<title>" \
  --env JOB_DESCRIPTION="<description>"
```

### 4. First Run

1. Start local script: `python -m upworkbot`
2. On first Approve, Playwright opens Chromium
3. Log in to Upwork manually — session saves for future runs

### Telegram Commands

- `/start` — Welcome + help
- `/status` — Pipeline stats
- `/jobs` — Recent jobs list
- `/accepted <job_id>` — Mark job as client-accepted

## Testing

```bash
python -m pytest tests/ -v
```

## Project Structure

```
upworkbot/
├── main.py           # Local: Telegram listener + Playwright
├── config.py         # Settings from .env (no API keys needed)
├── state.py          # Job state machine
├── scanner/          # RSS parsing + filtering (used by Routine)
├── ai/               # Parse helper only (Claude IS the Routine)
├── telegram/         # Bot handlers + formatters
├── browser/          # Playwright semi-auto submission
├── db/               # SQLite repository
└── utils/            # Retry logic, logging

routine/
├── scan_and_propose.md    # Hourly scan Routine prompt
└── write_deliverable.md   # Deliverable generation Routine prompt
```
