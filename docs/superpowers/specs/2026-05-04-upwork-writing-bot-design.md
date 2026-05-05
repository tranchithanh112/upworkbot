# Upwork Writing Bot — Design Spec

## Context

Build a fully automated Upwork writing job pipeline that minimizes manual effort to two Telegram taps per job (approve proposal, approve deliverable). The user is new to Upwork with no existing portfolio or reviews, writes in both English and Vietnamese, and specializes in content writing, blog/SEO, copywriting, and ghostwriting with a professional & direct tone.

The system runs on a local Windows PC as a single Python asyncio process.

## Architecture

### Runtime
- **Python 3.12+** with asyncio event loop
- **Single process** running: APScheduler (cron), Telegram bot (long-polling), Playwright (on-demand)
- **SQLite** for persistent state (jobs, proposals, deliverables)
- **No external services** beyond APIs (Anthropic, Telegram, Upwork RSS)

### Project Structure

```
D:/Training/Upworkbot/
├── upworkbot/
│   ├── __init__.py
│   ├── main.py                 # asyncio entry, starts scheduler + telegram
│   ├── config.py               # pydantic-settings, loads .env
│   ├── state.py                # JobState enum + transition validation
│   ├── scanner/
│   │   ├── __init__.py
│   │   ├── rss_fetcher.py      # fetch + parse Upwork RSS feeds
│   │   └── filters.py          # budget, keyword, dedup filters
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── client.py           # async Anthropic SDK wrapper with retry
│   │   └── prompts.py          # proposal + deliverable prompt templates
│   ├── telegram/
│   │   ├── __init__.py
│   │   ├── bot.py              # PTB v20 Application setup
│   │   ├── handlers.py         # yes/no callbacks, /accepted, /status, /jobs
│   │   └── formatters.py       # job cards, proposal previews for Telegram
│   ├── browser/
│   │   ├── __init__.py
│   │   └── upwork.py           # Playwright: proposal page + delivery page
│   ├── db/
│   │   ├── __init__.py
│   │   ├── schema.sql          # CREATE TABLE statements
│   │   └── repository.py       # async SQLite CRUD with state validation
│   └── utils/
│       ├── __init__.py
│       ├── retry.py            # exponential backoff decorator
│       └── logging.py          # structured logging
├── tests/
│   ├── test_filters.py
│   ├── test_state.py
│   ├── test_prompts.py
│   ├── test_repository.py
│   └── test_formatters.py
├── .env.example
├── pyproject.toml
└── README.md
```

## Job State Machine

```
NEW
 └→ PROPOSAL_GENERATED
     └→ SENT_TO_USER
         ├→ REJECTED (terminal)
         └→ USER_APPROVED
             └→ PROPOSAL_PAGE_OPENED
                 └→ WAITING_ACCEPTANCE
                     ├→ EXPIRED (terminal, auto after 14 days)
                     └→ CLIENT_ACCEPTED
                         └→ DELIVERABLE_GENERATED
                             └→ DELIVERABLE_SENT
                                 ├→ DELIVERABLE_REJECTED (back to DELIVERABLE_GENERATED for regen)
                                 └→ DELIVERABLE_APPROVED
                                     └→ DELIVERY_PAGE_OPENED
                                         └→ DONE (terminal)
```

Valid transitions enforced in `state.py` as a dict:

```python
TRANSITIONS = {
    "new": ["proposal_generated"],
    "proposal_generated": ["sent_to_user"],
    "sent_to_user": ["user_approved", "rejected"],
    "user_approved": ["proposal_page_opened"],
    "proposal_page_opened": ["waiting_acceptance"],
    "waiting_acceptance": ["client_accepted", "expired"],
    "client_accepted": ["deliverable_generated"],
    "deliverable_generated": ["deliverable_sent"],
    "deliverable_sent": ["deliverable_approved", "deliverable_rejected"],
    "deliverable_rejected": ["deliverable_generated"],
    "deliverable_approved": ["delivery_page_opened"],
    "delivery_page_opened": ["done"],
}
```

## Database Schema

```sql
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,              -- UUID
    upwork_url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    budget REAL,
    budget_type TEXT,                  -- 'fixed' or 'hourly'
    category TEXT,
    skills TEXT,                       -- JSON array
    client_country TEXT,
    client_rating REAL,
    client_spend TEXT,
    posted_at TIMESTAMP,
    state TEXT NOT NULL DEFAULT 'new',
    proposal TEXT,
    deliverable TEXT,
    bid_amount REAL,
    telegram_msg_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE scan_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    jobs_found INTEGER,
    jobs_matched INTEGER,
    jobs_new INTEGER
);
```

## Component Details

### 1. RSS Scanner (`scanner/rss_fetcher.py`)

**Upwork RSS feeds:**
- `https://www.upwork.com/ab/feed/jobs/rss?q=writing&sort=recency`
- `https://www.upwork.com/ab/feed/jobs/rss?q=content+writing&sort=recency`
- `https://www.upwork.com/ab/feed/jobs/rss?q=copywriting&sort=recency`
- `https://www.upwork.com/ab/feed/jobs/rss?q=blog+writing&sort=recency`
- `https://www.upwork.com/ab/feed/jobs/rss?q=ghostwriting&sort=recency`

Fetches all feeds, deduplicates by URL, returns list of parsed job dicts.

**Schedule:** Every 60 minutes via APScheduler.

### 2. Filters (`scanner/filters.py`)

Sequential filter chain:
1. **Dedup:** Skip jobs already in database (by `upwork_url`)
2. **Budget:** `budget >= 50` for fixed-price. For hourly, `hourly_rate * 10 >= 50` (estimate 10hr min)
3. **Keywords:** Title or description contains at least one of: `writing`, `content`, `copywriting`, `blog`, `ghostwriting`, `article`, `SEO`, `copy`
4. **Language:** Accept English and Vietnamese jobs
5. **Recency:** Skip jobs older than 24 hours

### 3. Claude AI (`ai/client.py` + `ai/prompts.py`)

**Proposal generation** (claude-sonnet-4-20250514 for speed + cost):

System prompt establishes writer profile:
- New freelancer, strong writing skills, no Upwork history yet
- Bilingual English/Vietnamese
- Professional, direct, no fluff
- Available to start immediately

User prompt provides job details. Claude generates:
- Personalized cover letter (150-250 words)
- Suggested bid amount (based on budget range)
- One relevant question to show engagement

**Deliverable generation** (claude-opus-4-0-20250414 for quality):

System prompt establishes writer context:
- Job description and requirements
- The proposal that was accepted
- Any client messages/instructions

Claude generates the full deliverable (article, blog post, copy, etc.) matching the job requirements.

**Retry logic:** Exponential backoff for 429/500 errors, max 3 retries.

### 4. Telegram Bot (`telegram/`)

**Library:** `python-telegram-bot` v20+ (async native)

**Commands:**
- `/start` — Register chat ID, show welcome
- `/status` — Show pipeline stats (jobs scanned, proposals sent, active jobs)
- `/jobs` — List recent jobs by state
- `/accepted <job_id>` — Mark job as client-accepted, trigger deliverable generation

**Inline callbacks (on notification messages):**
- `approve_<job_id>` — Approve proposal, trigger Playwright
- `reject_<job_id>` — Reject proposal
- `approve_deliverable_<job_id>` — Approve deliverable, trigger Playwright
- `reject_deliverable_<job_id>` — Reject, ask Claude to regenerate

**Notification format (job card):**
```
📋 New Writing Job

Title: [job title]
Budget: $[amount] ([type])
Skills: [skill list]
Client: [country] ⭐ [rating] | $[spend] spent

📝 Proposal:
[generated proposal text]

💰 Suggested bid: $[amount]

[✅ Approve] [❌ Reject]
```

**Security:** Only responds to configured `TELEGRAM_CHAT_ID`. Ignores other users.

### 5. Browser Automation (`browser/upwork.py`)

**Playwright (async, Chromium):**

Maintains persistent browser context with Upwork login session (stored in `~/.upworkbot/browser_data/`).

**Proposal submission (semi-auto):**
1. Navigate to job URL
2. Click "Submit a Proposal"
3. Fill cover letter field with generated proposal
4. Set bid amount
5. **Stop** — leave page open for user to review and click Submit
6. Bot sends Telegram message: "Proposal page ready. Tap ✅ after you submit."
7. User taps ✅ → state moves to `WAITING_ACCEPTANCE`

**Deliverable submission (semi-auto):**
1. Navigate to active contract page
2. Click "Submit Work"
3. Fill deliverable text/upload file
4. **Stop** — leave page open for user to review and click Submit
5. Bot sends Telegram message: "Delivery page ready. Tap ✅ after you submit."
6. User taps ✅ → state moves to `DONE`

**Login handling:** On first run, opens Upwork login page. User logs in manually. Session persists in browser context.

### 6. Config (`config.py`)

```python
class Settings(BaseSettings):
    anthropic_api_key: str
    telegram_bot_token: str
    telegram_chat_id: int
    upwork_rss_feeds: list[str]     # RSS feed URLs
    min_budget: float = 50.0
    scan_interval_minutes: int = 60
    keywords: list[str] = ["writing", "content", "copywriting", "blog", "ghostwriting", "article", "SEO"]
    proposal_model: str = "claude-sonnet-4-20250514"
    deliverable_model: str = "claude-opus-4-0-20250414"
    db_path: str = "upworkbot.db"
    browser_data_dir: str = "~/.upworkbot/browser_data"

    model_config = SettingsConfigDict(env_file=".env")
```

## Data Flow — Complete Happy Path

```
[Hourly Cron]
    │
    ▼
Fetch 5 RSS feeds → Parse → Dedup → Filter (budget/keywords/recency)
    │
    ▼ (new matching jobs)
Store in DB as NEW → Claude Sonnet generates proposal → PROPOSAL_GENERATED
    │
    ▼
Send Telegram card with [Approve][Reject] buttons → SENT_TO_USER
    │
    ▼ (user taps Approve)
USER_APPROVED → Playwright opens Upwork proposal page pre-filled
    │
    ▼ (user clicks Submit on Upwork)
Mark PROPOSAL_PAGE_OPENED → WAITING_ACCEPTANCE
    │
    ▼ (user types /accepted job123)
CLIENT_ACCEPTED → Claude Opus writes deliverable → DELIVERABLE_GENERATED
    │
    ▼
Send deliverable preview to Telegram with [Approve][Reject] → DELIVERABLE_SENT
    │
    ▼ (user taps Approve)
DELIVERABLE_APPROVED → Playwright opens Upwork delivery page pre-filled
    │
    ▼ (user clicks Submit on Upwork)
DELIVERY_PAGE_OPENED → DONE
```

## Error Handling

| Scenario | Handling |
|---|---|
| RSS feed down | Log warning, skip feed, continue with others |
| Claude API rate limit | Exponential backoff, max 3 retries, then skip job (retry next scan) |
| Claude API error | Log, keep job in current state, retry next cycle |
| Telegram send failure | Retry 3x with backoff, log if all fail |
| Playwright browser crash | Restart browser context, retry operation once |
| Upwork login expired | Send Telegram alert "Login expired, please re-login" |
| Duplicate job from RSS | Dedup by `upwork_url` UNIQUE constraint |
| Invalid state transition | Raise error, log, don't corrupt state |

## Testing Strategy

| Layer | What to test | Tool |
|---|---|---|
| `filters.py` | Budget/keyword/dedup logic with sample jobs | pytest |
| `state.py` | Valid/invalid state transitions | pytest |
| `prompts.py` | Prompt template formatting (no API calls) | pytest |
| `repository.py` | CRUD ops, state transitions, dedup | pytest + aiosqlite in-memory |
| `formatters.py` | Telegram message formatting | pytest |
| `rss_fetcher.py` | RSS parsing with sample XML | pytest + fixtures |
| `ai/client.py` | Mock Anthropic client, verify prompt construction | pytest + unittest.mock |
| Integration | Full flow: scan → filter → notify → approve | pytest-asyncio |

## Verification Plan

1. **Unit tests pass:** `pytest tests/`
2. **Manual smoke test:**
   - Start bot: `python -m upworkbot.main`
   - Verify RSS scan runs and finds jobs
   - Verify Telegram notification arrives with job card
   - Tap Approve, verify Playwright opens Upwork
   - Type `/accepted <id>`, verify deliverable generates
   - Tap Approve deliverable, verify Playwright opens delivery page
3. **Edge cases:**
   - No matching jobs in scan (should log "0 matches", no notification)
   - Tap Reject (job moves to REJECTED, no further action)
   - `/accepted` with invalid job ID (error message in Telegram)
   - Bot restart mid-pipeline (APScheduler resumes, pending jobs stay in DB)

## Dependencies

```
python = ">=3.12"
anthropic = ">=0.40"
python-telegram-bot = ">=20.0"
playwright = ">=1.40"
apscheduler = ">=3.10"
aiosqlite = ">=0.19"
feedparser = ">=6.0"
aiohttp = ">=3.9"
pydantic-settings = ">=2.0"
pytest = ">=8.0"
pytest-asyncio = ">=0.23"
```

## Future Enhancements (Out of Scope)

- Auto-detect client acceptance via Upwork notification scraping
- VPS deployment with systemd service
- Portfolio builder (save deliverables as writing samples)
- Analytics dashboard (win rate, earnings tracking)
- Multi-account support
- Email notification fallback
