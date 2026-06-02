"""Distribution channels — email and Slack."""
from src.distribution.email import send_email, send_daily_note
from src.distribution.slack import send_slack

__all__ = ["send_email", "send_daily_note", "send_slack"]
