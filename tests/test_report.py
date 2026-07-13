"""Unit tests for the pure report logic (no network, no credentials)."""

from __future__ import annotations

from datetime import date

from src.report import (
    Meeting,
    build_report,
    filter_meetings,
    is_meeting,
    normalize_event,
)

TZ = "Asia/Seoul"


def timed_event(summary="Sync", start="2026-07-13T10:00:00+09:00", **extra):
    event = {
        "summary": summary,
        "start": {"dateTime": start},
        "end": {"dateTime": "2026-07-13T11:00:00+09:00"},
    }
    event.update(extra)
    return event


def all_day_event(summary="Company holiday"):
    return {
        "summary": summary,
        "start": {"date": "2026-07-13"},
        "end": {"date": "2026-07-14"},
    }


def test_is_meeting_accepts_timed_busy_event():
    assert is_meeting(timed_event()) is True


def test_is_meeting_skips_all_day():
    assert is_meeting(all_day_event()) is False


def test_is_meeting_skips_transparent_free():
    assert is_meeting(timed_event(transparency="transparent")) is False


def test_is_meeting_skips_cancelled():
    assert is_meeting(timed_event(status="cancelled")) is False


def test_is_meeting_accepts_opaque_explicitly():
    assert is_meeting(timed_event(transparency="opaque")) is True


def test_normalize_event_parses_times_and_summary():
    m = normalize_event(timed_event(summary="Demo", location="Room A"), TZ)
    assert isinstance(m, Meeting)
    assert m.summary == "Demo"
    assert m.all_day is False
    assert m.start is not None and m.start.hour == 10
    assert m.location == "Room A"


def test_normalize_event_missing_title():
    event = timed_event()
    del event["summary"]
    m = normalize_event(event, TZ)
    assert m.summary == "(no title)"


def test_filter_meetings_keeps_order_and_drops_non_meetings():
    events = [
        timed_event(summary="A", start="2026-07-13T09:00:00+09:00"),
        all_day_event(),
        timed_event(summary="B", start="2026-07-13T14:00:00+09:00"),
        timed_event(summary="Cancelled", status="cancelled"),
    ]
    meetings = filter_meetings(events, TZ)
    assert [m.summary for m in meetings] == ["A", "B"]


def test_build_report_lists_meetings():
    meetings = filter_meetings(
        [
            timed_event(summary="Standup", start="2026-07-13T09:00:00+09:00"),
            timed_event(summary="Client call", start="2026-07-13T15:00:00+09:00"),
        ],
        TZ,
    )
    text = build_report(meetings, date(2026, 7, 13))
    assert "2026-07-13" in text
    assert "2 meeting(s)" in text
    assert "Standup" in text
    assert "Client call" in text
    assert "09:00" in text


def test_build_report_empty_day_message_is_total():
    text = build_report([], date(2026, 7, 13))
    assert "No meetings" in text
