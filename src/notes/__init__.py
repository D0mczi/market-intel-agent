"""Note generation — daily, weekly, alerts, LinkedIn."""
from src.notes.daily import generate_daily_note, _render_template, _format_data_summary
from src.notes.weekly import generate_weekly_note, _render_template as _render_weekly
from src.notes.alerts import (
    generate_spike_alert,
    generate_negative_price_alert,
    generate_alerts_for_signals,
)
from src.notes.linkedin import generate_linkedin_post

__all__ = [
    "generate_daily_note",
    "generate_weekly_note",
    "generate_spike_alert",
    "generate_negative_price_alert",
    "generate_alerts_for_signals",
    "generate_linkedin_post",
]
