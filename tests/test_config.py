"""Unit tests for config loading/validation (no network, no credentials)."""

from __future__ import annotations

import pytest

from src.config import Config, ConfigError, parse_report_time


def base_env(**overrides):
    env = {
        "SLACK_USER_TOKEN": "xoxp-real-user-token",
        "SLACK_CHANNEL_ID": "C123",
        "GOOGLE_CREDENTIALS_PATH": "credentials.json",
        "GOOGLE_TOKEN_PATH": "token.json",
    }
    env.update(overrides)
    return env


def test_from_env_populates_defaults():
    cfg = Config.from_env(base_env())
    assert cfg.slack_user_token == "xoxp-real-user-token"
    assert cfg.google_calendar_id == "primary"
    assert cfg.timezone == "Asia/Seoul"
    assert cfg.report_time == "08:00"
    assert cfg.report_hour_minute == (8, 0)


def test_from_env_overrides():
    cfg = Config.from_env(
        base_env(
            GOOGLE_CALENDAR_ID="team@group.calendar.google.com",
            TIMEZONE="America/New_York",
            REPORT_TIME="07:30",
        )
    )
    assert cfg.google_calendar_id == "team@group.calendar.google.com"
    assert cfg.timezone == "America/New_York"
    assert cfg.report_hour_minute == (7, 30)


def test_missing_required_lists_all():
    env = base_env()
    del env["SLACK_CHANNEL_ID"]
    del env["GOOGLE_TOKEN_PATH"]
    with pytest.raises(ConfigError) as exc:
        Config.from_env(env)
    msg = str(exc.value)
    assert "SLACK_CHANNEL_ID" in msg
    assert "GOOGLE_TOKEN_PATH" in msg


def test_blank_required_treated_as_missing():
    with pytest.raises(ConfigError) as exc:
        Config.from_env(base_env(SLACK_USER_TOKEN="   "))
    assert "SLACK_USER_TOKEN" in str(exc.value)


def test_bot_token_rejected():
    with pytest.raises(ConfigError) as exc:
        Config.from_env(base_env(SLACK_USER_TOKEN="xoxb-bot-token"))
    assert "xoxp" in str(exc.value)


def test_invalid_report_time_rejected():
    with pytest.raises(ConfigError):
        Config.from_env(base_env(REPORT_TIME="25:00"))
    with pytest.raises(ConfigError):
        Config.from_env(base_env(REPORT_TIME="8am"))


@pytest.mark.parametrize(
    ("value", "expected"),
    [("08:00", (8, 0)), ("00:00", (0, 0)), ("23:59", (23, 59)), ("7:5", (7, 5))],
)
def test_parse_report_time_valid(value, expected):
    assert parse_report_time(value) == expected


@pytest.mark.parametrize("value", ["24:00", "12:60", "-1:00", "noon", "1:2:3", ""])
def test_parse_report_time_invalid(value):
    with pytest.raises(ConfigError):
        parse_report_time(value)
