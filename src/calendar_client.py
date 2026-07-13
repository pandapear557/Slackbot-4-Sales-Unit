"""Google Calendar integration (thin I/O edge).

Builds OAuth credentials from the cached token (refreshing when needed, or
running the InstalledAppFlow on first run) and fetches the current day's
events. All timezone-sensitive logic uses the configured TIMEZONE.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from .config import Config

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def _load_credentials(config: Config) -> Credentials:
    """Load cached credentials, refreshing or running OAuth as required."""
    creds: Credentials | None = None
    if os.path.exists(config.google_token_path):
        creds = Credentials.from_authorized_user_file(config.google_token_path, SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        logger.info("Refreshing expired Google credentials.")
        creds.refresh(Request())
    else:
        logger.info("No valid Google credentials; starting OAuth flow.")
        flow = InstalledAppFlow.from_client_secrets_file(
            config.google_credentials_path, SCOPES
        )
        creds = flow.run_local_server(port=0)

    # Cache the (possibly refreshed) token for next run.
    with open(config.google_token_path, "w", encoding="utf-8") as fh:
        fh.write(creds.to_json())
    return creds


def _day_window(timezone: str, now: datetime | None) -> tuple[datetime, datetime]:
    """Return [start, end) datetimes bounding "today" in the given timezone."""
    tz = ZoneInfo(timezone)
    current = now.astimezone(tz) if now is not None else datetime.now(tz)
    start = current.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start, end


def fetch_todays_events(config: Config, now: datetime | None = None) -> list[dict]:
    """Fetch raw Google Calendar events for today's window in TIMEZONE.

    Uses singleEvents=True and orderBy=startTime so recurring events are
    expanded and results are chronologically ordered. Returns the raw event
    dicts; filtering into "meetings" is handled by the pure report module.
    """
    creds = _load_credentials(config)
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)

    start, end = _day_window(config.timezone, now)
    logger.info(
        "Fetching events for %s (%s) from calendar %s",
        start.date().isoformat(),
        config.timezone,
        config.google_calendar_id,
    )
    result = (
        service.events()
        .list(
            calendarId=config.google_calendar_id,
            timeMin=start.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return result.get("items", [])
