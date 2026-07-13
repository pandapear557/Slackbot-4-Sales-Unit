"""Configuration loading and validation.

Loads all deployment-specific values from environment variables and fails
loudly at startup if anything required is missing or obviously wrong.

This module intentionally imports nothing heavy (no Slack/Google libraries)
so it can be unit-tested without those dependencies installed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

# Optional: load a local .env file if python-dotenv is available. This is a
# convenience for local development and must never be required for the module
# to import (tests run without it).
try:  # pragma: no cover - trivial import guard
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


DEFAULT_CALENDAR_ID = "primary"
DEFAULT_TIMEZONE = "Asia/Seoul"
DEFAULT_REPORT_TIME = "08:00"

# Environment variables that must be present (no sensible default).
REQUIRED_VARS = (
    "SLACK_USER_TOKEN",
    "SLACK_CHANNEL_ID",
    "GOOGLE_CREDENTIALS_PATH",
    "GOOGLE_TOKEN_PATH",
)


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    """Validated runtime configuration."""

    slack_user_token: str
    slack_channel_id: str
    google_credentials_path: str
    google_token_path: str
    google_calendar_id: str = DEFAULT_CALENDAR_ID
    timezone: str = DEFAULT_TIMEZONE
    report_time: str = DEFAULT_REPORT_TIME

    @property
    def report_hour_minute(self) -> tuple[int, int]:
        """Parse REPORT_TIME ('HH:MM') into an (hour, minute) tuple."""
        return parse_report_time(self.report_time)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Config:
        """Build a Config from environment variables.

        Raises ConfigError listing every missing required variable, and
        guards against accidentally supplying a bot token where a user
        token (xoxp-) is required.
        """
        source = os.environ if env is None else env

        missing = [
            name for name in REQUIRED_VARS if not (source.get(name) or "").strip()
        ]
        if missing:
            raise ConfigError(
                "Missing required environment variable(s): "
                + ", ".join(missing)
                + ". See .env.example for documentation."
            )

        slack_user_token = source["SLACK_USER_TOKEN"].strip()
        if slack_user_token.startswith("xoxb-"):
            raise ConfigError(
                "SLACK_USER_TOKEN looks like a bot token (xoxb-). This project "
                "must post the daily report AS THE USER, which requires a user "
                "token (xoxp-) with the chat:write scope. See CLAUDE.md §5."
            )

        report_time = (source.get("REPORT_TIME") or DEFAULT_REPORT_TIME).strip()
        # Validate eagerly so bad config fails at startup, not at 08:00.
        parse_report_time(report_time)

        return cls(
            slack_user_token=slack_user_token,
            slack_channel_id=source["SLACK_CHANNEL_ID"].strip(),
            google_credentials_path=source["GOOGLE_CREDENTIALS_PATH"].strip(),
            google_token_path=source["GOOGLE_TOKEN_PATH"].strip(),
            google_calendar_id=(
                source.get("GOOGLE_CALENDAR_ID") or DEFAULT_CALENDAR_ID
            ).strip(),
            timezone=(source.get("TIMEZONE") or DEFAULT_TIMEZONE).strip(),
            report_time=report_time,
        )


def parse_report_time(value: str) -> tuple[int, int]:
    """Parse an 'HH:MM' 24-hour string into (hour, minute).

    Raises ConfigError on any malformed or out-of-range value.
    """
    parts = value.split(":")
    if len(parts) != 2:
        raise ConfigError(f"REPORT_TIME must be 'HH:MM', got {value!r}.")
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError as exc:
        raise ConfigError(
            f"REPORT_TIME must be numeric 'HH:MM', got {value!r}."
        ) from exc
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ConfigError(f"REPORT_TIME out of range (00:00-23:59), got {value!r}.")
    return hour, minute
