"""Email distribution for approved notes and alerts."""
from __future__ import annotations

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List

from config.settings import settings

logger = logging.getLogger(__name__)


def send_email(subject: str, body: str, recipients: List[str]) -> bool:
    """Send an email via SMTP. Returns True on success."""
    if not settings.smtp_host or not settings.smtp_user or not recipients:
        logger.info("Email not configured — skipping send. Subject: %s", subject)
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_user
        msg["To"] = ", ".join(recipients)
        msg.attach(MIMEText(body, "plain"))
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_user, recipients, msg.as_string())
        logger.info("Email sent to %s: %s", recipients, subject)
        return True
    except Exception as e:
        logger.error("Email send failed: %s", e)
        return False


def send_daily_note(subject: str, body: str) -> bool:
    recipients = settings.email_recipients_list
    if not recipients:
        logger.info("No email recipients configured.")
        return False
    return send_email(subject, body, recipients)
