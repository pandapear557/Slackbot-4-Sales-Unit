"""Pure report-building and meeting-filtering logic.

Everything in this module is pure: no network, no environment access, no
clock reads. This keeps the business rules (what counts as a meeting, how the
report reads) trivially unit-testable without live Slack/Google calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Meeting:
    """A normalized calendar meeting.

    `start` and `end` are timezone-aware datetimes for timed events, or None
    for events that carry only a date (all-day). `all_day` records whether the
    source event was an all-day event.
    """

    summary: str
    start: datetime | None
    end: datetime | None
    all_day: bool
    location: str | None = None


def is_meeting(event: dict) -> bool:
    """Predicate deciding whether a raw Google Calendar event is a "meeting".

    Rule (documented per CLAUDE.md §6):
      - Skip all-day events (events whose start has a `date` but no
        `dateTime`) — these are typically reminders/OOO, not meetings.
      - Skip events marked transparent (`transparency == "transparent"`),
        i.e. shown as "free" rather than "busy".
      - Skip cancelled events (`status == "cancelled"`).
    Everything else counts as a meeting.
    """
    if event.get("status") == "cancelled":
        return False
    if event.get("transparency") == "transparent":
        return False
    start = event.get("start", {})
    # All-day events use `date`; timed events use `dateTime`.
    if "dateTime" not in start:
        return False
    return True


def _parse_dt(node: dict, tz: ZoneInfo) -> datetime | None:
    """Parse a Google event start/end node into an aware datetime, or None."""
    value = node.get("dateTime")
    if not value:
        return None
    # Python 3.11 fromisoformat handles the trailing 'Z' and offsets.
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def normalize_event(event: dict, timezone: str = "Asia/Seoul") -> Meeting:
    """Convert a raw Google Calendar event dict into a Meeting."""
    tz = ZoneInfo(timezone)
    start_node = event.get("start", {})
    end_node = event.get("end", {})
    all_day = "dateTime" not in start_node
    return Meeting(
        summary=event.get("summary") or "(no title)",
        start=_parse_dt(start_node, tz),
        end=_parse_dt(end_node, tz),
        all_day=all_day,
        location=event.get("location"),
    )


def filter_meetings(events: list[dict], timezone: str = "Asia/Seoul") -> list[Meeting]:
    """Filter raw events to meetings and normalize them, preserving order."""
    return [normalize_event(e, timezone) for e in events if is_meeting(e)]


def _format_time(dt: datetime | None) -> str:
    return dt.strftime("%H:%M") if dt is not None else "--:--"


def build_report(meetings: list[Meeting], report_date: date) -> str:
    """Build the daily report message text from a list of meetings.

    Callers are expected to only invoke this when there is at least one
    meeting (empty days post nothing — see CLAUDE.md §11.5). If called with
    an empty list it still returns a coherent (empty-day) message so the
    function stays total and testable.
    """
    header = f":calendar: *Daily Meeting Report — {report_date.isoformat()}*"
    if not meetings:
        return f"{header}\nNo meetings scheduled today."

    lines = [header, f"You have {len(meetings)} meeting(s) today:"]
    for m in meetings:
        window = f"{_format_time(m.start)}–{_format_time(m.end)}"
        line = f"• {window}  {m.summary}"
        if m.location:
            line += f"  _( {m.location} )_"
        lines.append(line)
    return "\n".join(lines)
