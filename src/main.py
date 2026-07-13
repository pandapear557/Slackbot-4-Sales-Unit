"""Entrypoint: wire config -> calendar -> report -> Slack, and schedule it.

Run modes:
    python -m src.main            # start the scheduler (posts daily at 08:00)
    python -m src.main --run-now  # run the job once immediately, then exit
"""

from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from .calendar_client import fetch_todays_events
from .config import Config
from .report import build_report, filter_meetings
from .scheduler import build_scheduler
from .slack_client import post_report

logger = logging.getLogger(__name__)

# Idempotency marker: the date (YYYY-MM-DD, in TIMEZONE) of the last day we
# successfully posted a report for. Persisted so a process restart near the
# trigger time does not double-post.
STATE_PATH = os.environ.get("REPORT_STATE_PATH", ".report_state")


def _already_posted(date_str: str) -> bool:
    try:
        with open(STATE_PATH, encoding="utf-8") as fh:
            return fh.read().strip() == date_str
    except FileNotFoundError:
        return False


def _mark_posted(date_str: str) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as fh:
        fh.write(date_str)


def run_job(config: Config, now: datetime | None = None) -> str | None:
    """Execute one daily-report cycle. Returns the posted ts, or None.

    Empty-day handling: if there are no meetings today, nothing is posted
    (CLAUDE.md §11.5). Idempotency: if a report for today was already posted,
    this is a no-op.
    """
    tz = ZoneInfo(config.timezone)
    current = now.astimezone(tz) if now is not None else datetime.now(tz)
    date_str = current.date().isoformat()

    if _already_posted(date_str):
        logger.info("Report for %s already posted; skipping.", date_str)
        return None

    events = fetch_todays_events(config, now=current)
    meetings = filter_meetings(events, timezone=config.timezone)

    if not meetings:
        logger.info("No meetings for %s; posting nothing.", date_str)
        return None

    text = build_report(meetings, current.date())
    ts = post_report(config, text)
    _mark_posted(date_str)
    return ts


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Slackbot-4-Sales-Unit daily report bot."
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Run the report job once immediately and exit (for testing).",
    )
    args = parser.parse_args(argv)

    # Fail loudly on bad config before doing anything else.
    config = Config.from_env()

    if args.run_now:
        logger.info("Running report job once (--run-now).")
        run_job(config)
        return

    scheduler = build_scheduler(config, lambda: run_job(config))
    logger.info("Starting scheduler; press Ctrl+C to exit.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):  # pragma: no cover
        logger.info("Scheduler stopped.")


if __name__ == "__main__":  # pragma: no cover
    main()
