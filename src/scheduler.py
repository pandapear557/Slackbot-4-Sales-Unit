"""Scheduling edge: registers the daily report job.

Uses APScheduler's BlockingScheduler with a CronTrigger evaluated in the
configured TIMEZONE, so "08:00" always means 08:00 in that zone regardless of
where the process runs.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Config

logger = logging.getLogger(__name__)


def build_scheduler(config: Config, job: Callable[[], None]) -> BlockingScheduler:
    """Return a BlockingScheduler with the daily report job registered.

    The job fires at REPORT_TIME (HH:MM) in TIMEZONE every day.
    """
    hour, minute = config.report_hour_minute
    scheduler = BlockingScheduler(timezone=config.timezone)
    trigger = CronTrigger(hour=hour, minute=minute, timezone=config.timezone)
    scheduler.add_job(
        job,
        trigger=trigger,
        id="daily_report",
        name="Daily meeting report",
        replace_existing=True,
        misfire_grace_time=3600,
        coalesce=True,
    )
    logger.info("Scheduled daily report at %02d:%02d %s", hour, minute, config.timezone)
    return scheduler
