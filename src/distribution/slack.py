"""Slack distribution for approved notes and alerts."""
from __future__ import annotations

import logging

import requests

from config.settings import settings

logger = logging.getLogger(__name__)


def send_slack(message: str, webhook_url: str = "") -> bool:
    """Post a message to a Slack incoming webhook."""
    url = webhook_url or settings.slack_webhook_url
    if not url or "hooks.slack.com" not in url:
        logger.info("Slack not configured — skipping send.")
        return False
    try:
        resp = requests.post(url, json={"text": message}, timeout=10)
        if resp.status_code == 200:
            logger.info("Slack message sent.")
            return True
        logger.warning("Slack send failed: %s", resp.text)
        return False
    except Exception as e:
        logger.error("Slack send error: %s", e)
        return False
