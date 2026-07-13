# Slackbot-4-Sales-Unit

A Slack bot for a sales team that reads your **Google Calendar** and, on any
day you have meetings, posts a **daily report** to Slack at **08:00
`Asia/Seoul`** — authored **as you**, not as a bot.

The "post as me, not as the bot" requirement drives the Slack auth choice: the
report is posted with a **user token (`xoxp-…`)**, never a bot token. See
[`CLAUDE.md`](CLAUDE.md) for the full design.

## How it works

```
08:00 Asia/Seoul (daily)
   → fetch today's Google Calendar events
   → filter to real meetings (skip all-day / free / cancelled)
   → no meetings? post nothing and exit
   → otherwise build the report and post it to Slack AS THE USER
```

## Project layout

```
src/
  config.py           # loads + validates env vars (fails loudly)
  calendar_client.py  # Google Calendar: fetch today's events
  slack_client.py     # posts the report AS THE USER (xoxp token)
  report.py           # PURE: filter meetings + build report text
  scheduler.py        # daily 08:00 APScheduler job
  main.py             # entrypoint (--run-now supported)
tests/                # unit tests for the pure logic + config validation
```

Business logic (what counts as a meeting, how the report reads) lives in the
pure `report.py` and is unit-tested without any live Slack/Google calls.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in real values locally
```

### Slack user token (`xoxp-…`)

Create a Slack app, add **`chat:write`** under **User Token Scopes**, install
it to your workspace, and complete OAuth to receive the `xoxp-` token. Put it
in `SLACK_USER_TOKEN`. Do **not** use a bot token (`xoxb-…`) — the app rejects
it at startup.

### Google Calendar

Create OAuth client credentials (Desktop app) in Google Cloud, download the
JSON to the path in `GOOGLE_CREDENTIALS_PATH`. The first run opens a browser to
authorize the read-only calendar scope and caches a token at
`GOOGLE_TOKEN_PATH` (gitignored).

## Environment variables

| Variable                  | Required | Default      | Purpose                                  |
| ------------------------- | -------- | ------------ | ---------------------------------------- |
| `SLACK_USER_TOKEN`        | yes      | —            | `xoxp-…` token; posts the report as you  |
| `SLACK_CHANNEL_ID`        | yes      | —            | Target channel for the daily thread      |
| `GOOGLE_CREDENTIALS_PATH` | yes      | —            | Google OAuth client secrets JSON path    |
| `GOOGLE_TOKEN_PATH`       | yes      | —            | Cached user token path (gitignored)      |
| `GOOGLE_CALENDAR_ID`      | no       | `primary`    | Calendar to read                         |
| `TIMEZONE`                | no       | `Asia/Seoul` | Timezone for all date/time logic         |
| `REPORT_TIME`             | no       | `08:00`      | Daily post time (HH:MM) in `TIMEZONE`    |

## Run

```bash
# Start the scheduler (posts daily at REPORT_TIME in TIMEZONE):
python -m src.main

# Run the job once immediately (for testing):
python -m src.main --run-now
```

Empty days post nothing. The job is idempotent — a small `.report_state` file
records the last posted date so a restart near 08:00 won't double-post.

## Development

```bash
pytest            # unit tests (no network / credentials needed)
ruff check .      # lint
ruff format .     # format
```
