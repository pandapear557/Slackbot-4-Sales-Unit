# CLAUDE.md

Guidance for AI assistants (and humans) working in this repository.

> **Project status: greenfield / pre-code.** As of this writing the repository
> is empty — there is no application code yet. This file documents the
> **intended design and conventions** so the first implementation lands in a
> consistent shape. Treat everything below describing files, commands, or
> structure as the **target plan**, not as something that already exists. As
> real code is added, update this file to match reality and remove the
> "planned" caveats.

---

## 1. What this project is

**Slackbot-4-Sales-Unit** is a Slack bot for a sales team. Its core job:

1. Read the user's **meeting schedule from Google Calendar**.
2. On any day that has meetings, at **08:00 local time that morning**,
   automatically create a **report thread in Slack** for the day.
3. Post that thread **as the user's own Slack account — not as the bot**.

The "post as me, not as the bot" requirement is the single most important
design constraint and drives the Slack authentication choice (see §5).

The schedule-driven posting is the primary flow. It is a **time-triggered
job**, not a Slack event — the bot wakes up on a daily schedule, checks the
calendar, and posts. Slack's Events API / interactivity is only needed later
if/when interactive features (slash commands, buttons, replies) are added.

---

## 2. Core behavior (the daily flow)

```
08:00 local time (daily)
   │
   ▼
Scheduler fires
   │
   ▼
Fetch today's events from Google Calendar
   │
   ├── no meetings today ──▶ do nothing, exit
   │
   ▼
Build the daily report message (meeting list / template)
   │
   ▼
Post a new message to the target Slack channel
   USING THE USER TOKEN (appears authored by the user, not the bot)
   │
   ▼
(optional) keep the message ts so later updates/replies thread under it
```

Design notes for whoever implements this:

- "Create a report **thread**" = post a parent message; subsequent
  per-meeting notes or follow-ups become threaded replies under it
  (`thread_ts` = the parent message's `ts`).
- Decide and document the **target channel** (env var, see §8).
- "Today" must be resolved in a fixed timezone — default **`Asia/Seoul`**.
  Never rely on the server's local timezone implicitly.

---

## 3. Tech stack (proposed defaults)

No code exists yet, so these are the chosen defaults. If the first commit
picks something different, update this section.

| Concern            | Choice                                                        |
| ------------------ | ------------------------------------------------------------- |
| Language           | Python 3.11+                                                  |
| Slack client       | `slack_sdk` (`WebClient`); add `slack_bolt` only if/when interactivity is needed |
| Google Calendar    | `google-api-python-client`, `google-auth`, `google-auth-oauthlib` |
| Scheduling         | `APScheduler` (in-process daily 08:00 cron) — or system cron / cloud scheduler if deployed serverless |
| Config / secrets   | `python-dotenv` + environment variables                       |
| Tests              | `pytest`                                                      |
| Lint / format      | `ruff`                                                        |
| Dependency mgmt    | `requirements.txt` (or `pyproject.toml` if preferred)        |

Why Python: mature, well-documented Google API + Slack client libraries, and
the logic is small and script-like. Node.js + `@slack/web-api` +
`googleapis` is an equally valid alternative if the team prefers JS — but pick
one and keep this file in sync.

---

## 4. Proposed project structure

```
Slackbot-4-Sales-Unit/
├── CLAUDE.md              # this file
├── README.md             # human-facing setup/run instructions
├── .env.example          # documents required env vars (no real secrets)
├── .gitignore            # must ignore .env, token caches, __pycache__, etc.
├── requirements.txt      # (or pyproject.toml)
├── src/
│   ├── main.py           # entrypoint: starts the scheduler / runs the job
│   ├── config.py         # loads + validates env vars
│   ├── calendar_client.py# Google Calendar: fetch today's meetings
│   ├── slack_client.py   # Slack: post report thread AS THE USER
│   ├── report.py         # builds the report message from meetings
│   └── scheduler.py      # registers the daily 08:00 job
└── tests/
    └── test_*.py
```

Keep modules small and single-purpose. Business logic (building the report,
deciding whether there are meetings) should be **pure and unit-testable**,
separate from the I/O clients so tests don't need live Slack/Google calls.

---

## 5. Slack authentication — the critical part

The bot must post **as the user**, so the message shows the user's name and
avatar rather than a bot identity.

- **User token (`xoxp-…`)** → posting with this makes the message appear
  authored by the user. **This is what this project uses for posting the
  report.** Required user scope: `chat:write`.
- **Bot token (`xoxb-…`)** → posts appear authored by the bot app. **Do NOT
  use the bot token to post the report**, or the requirement is violated.

How to obtain the user token: create a Slack app, add `chat:write` (and any
other needed scopes) under **User Token Scopes**, install the app to the
workspace, and complete the OAuth flow to receive the `xoxp-` token. Store it
securely (env var / secret manager) — **never commit it**.

> ⚠️ User tokens are tied to a real person's account and are sensitive. Treat
> leaks as account compromise. They can also be revoked if the user leaves the
> workspace or reinstalls — handle auth errors gracefully.

If interactive features are added later, a **bot token** may additionally be
needed for those (event handling, slash commands) — but the report post itself
stays on the user token.

---

## 6. Google Calendar integration

- Use OAuth 2.0 to access the user's calendar. The read-only scope
  `https://www.googleapis.com/auth/calendar.readonly` is sufficient for
  fetching meetings.
- The first auth produces a refresh token; cache it (e.g. `token.json`) and
  **gitignore it**. Use it to mint access tokens on each run.
- Query `events.list` for the current day's time window (in `Asia/Seoul`),
  `singleEvents=true`, `orderBy=startTime`.
- Define what counts as a "meeting" — e.g. events with attendees, or not
  marked all-day/free. Document the rule once decided.

---

## 7. Scheduling

- Core trigger is **daily at 08:00 `Asia/Seoul`**.
- Default: `APScheduler` `CronTrigger(hour=8, minute=0, timezone="Asia/Seoul")`
  inside a long-running process (`main.py`).
- Alternative for serverless/cron deployments: a cloud scheduler (e.g. cron,
  GitHub Actions schedule, cloud function timer) invokes the job once at 08:00;
  in that model the process is short-lived and APScheduler isn't needed.
- Always make the job **idempotent / safe to re-run** — guard against posting
  duplicate threads if the job fires twice.

---

## 8. Configuration & environment variables

All secrets and deployment-specific values come from environment variables.
Keep a committed `.env.example` documenting every variable (with placeholder
values), and load real values from an un-committed `.env`.

Planned variables:

| Variable                  | Purpose                                              |
| ------------------------- | ---------------------------------------------------- |
| `SLACK_USER_TOKEN`        | `xoxp-…` token used to post the report **as the user** |
| `SLACK_CHANNEL_ID`        | Target channel where the daily thread is posted      |
| `GOOGLE_CREDENTIALS_PATH` | Path to Google OAuth client secrets JSON             |
| `GOOGLE_TOKEN_PATH`       | Path to cached user token (gitignored)               |
| `GOOGLE_CALENDAR_ID`      | Calendar to read (default `primary`)                 |
| `TIMEZONE`                | Default `Asia/Seoul`                                 |
| `REPORT_TIME`             | Default `08:00`                                      |
| `SLACK_BOT_TOKEN`         | `xoxb-…` — only if interactive features are added    |

**Never commit real tokens, secrets, or token cache files.** Verify
`.gitignore` covers `.env`, `*token*.json`, and credential files before the
first commit.

---

## 9. Development workflow

> Commands below are the **planned** workflow; they work once the
> corresponding files exist. Update them as the implementation lands.

```bash
# setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in real values locally

# run (starts the scheduler; posts at 08:00)
python -m src.main

# run the job once immediately (for testing) — implement a flag/entrypoint for this
python -m src.main --run-now

# tests
pytest

# lint / format
ruff check .
ruff format .
```

When implementing, also add a way to **trigger the daily job on demand**
(e.g. `--run-now`) so it can be tested without waiting for 08:00.

### Git / branching

- Active development branch for this work: **`claude/claude-md-docs-w86ie4`**.
- Do not push to other branches without explicit permission.
- Do not open a pull request unless explicitly asked.
- Write clear, descriptive commit messages.

---

## 10. Conventions

- Keep I/O (Slack, Google, scheduler) at the edges; keep report-building
  logic pure and unit-tested.
- Fail loudly on missing/invalid config at startup, not midway through a run.
- Handle and log auth errors (expired/revoked tokens) gracefully.
- All date/time logic goes through the configured `TIMEZONE` — no naive
  `datetime.now()` for scheduling decisions.
- Secrets only via env vars; never hard-coded, never committed.
- Follow `ruff`'s defaults for style; match the surrounding code.

---

## 11. Key gotchas (read before implementing)

1. **User token, not bot token, for the report post.** This is the whole
   point of the project (§5). Using `xoxb-` here is a bug.
2. **Timezone correctness.** "Today" and "08:00" must be evaluated in
   `Asia/Seoul`, independent of where the code runs.
3. **Idempotency.** Don't double-post if the scheduler fires twice or the
   process restarts near 08:00.
4. **Secret hygiene.** `.env`, OAuth client secrets, and the Google token
   cache must all be gitignored before the first commit.
5. **Empty-day handling.** No meetings → post nothing (or a clearly defined
   "no meetings" message — decide and document).

---

*Keep this file current. When the actual stack, structure, or commands differ
from what's above, edit this file in the same change so it never goes stale.*
