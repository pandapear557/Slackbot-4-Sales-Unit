"""Slack integration (thin I/O edge).

Posts the daily report to the target channel using the USER token (xoxp-),
so the message appears authored by the user rather than by the bot app. This
"post as me, not as the bot" behavior is the core requirement (CLAUDE.md §5)
and is entirely a consequence of using the xoxp- user token below.
"""

from __future__ import annotations

import logging

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from .config import Config

logger = logging.getLogger(__name__)


def build_client(config: Config) -> WebClient:
    """Create a Slack WebClient authenticated as the user (xoxp- token)."""
    return WebClient(token=config.slack_user_token)


def post_report(config: Config, text: str, thread_ts: str | None = None) -> str:
    """Post the report to the configured channel and return the message ts.

    Because the client is authenticated with the user token, the message is
    authored by the user. Pass `thread_ts` to reply under an existing parent
    (e.g. per-meeting follow-ups); omit it to create the parent report.
    """
    client = build_client(config)
    try:
        response = client.chat_postMessage(
            channel=config.slack_channel_id,
            text=text,
            thread_ts=thread_ts,
        )
    except SlackApiError as exc:
        logger.error("Slack post failed: %s", exc.response.get("error"))
        raise
    ts = response["ts"]
    logger.info("Posted report to %s (ts=%s)", config.slack_channel_id, ts)
    return ts
