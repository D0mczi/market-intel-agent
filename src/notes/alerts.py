"""Alert generation for major price spikes and negative price events."""
from __future__ import annotations

import logging
from typing import List

from src.storage.models import MarketNote, MarketSignal

logger = logging.getLogger(__name__)


def generate_spike_alert(signal: MarketSignal) -> MarketNote:
    """Generate a short alert for a price spike."""
    content = f"""──────────────────────────────────────────────────────
enspired — PRICE SPIKE ALERT
──────────────────────────────────────────────────────
Market: {signal.market}
Time: {signal.timestamp_utc}
Severity: {signal.severity.upper()}
Price: {signal.value:.2f} EUR/MWh
Context: {signal.statistical_context}

Description: {signal.description}

ACTION: BESS discharge opportunity; peak-shaving contract trigger;
review intraday positions.
──────────────────────────────────────────────────────
"""
    return MarketNote(
        note_date=str(signal.timestamp_utc)[:10] if signal.timestamp_utc else "",
        note_type="alert_spike",
        markets=[signal.market],
        content=content,
        linked_signals=[signal.id],
        confidence=signal.confidence,
        data_limitations="Real-time alert; analyst review still required.",
        status="draft",
    )


def generate_negative_price_alert(signal: MarketSignal) -> MarketNote:
    """Generate a short alert for a negative price event."""
    content = f"""──────────────────────────────────────────────────────
enspired — NEGATIVE PRICE ALERT
──────────────────────────────────────────────────────
Market: {signal.market}
Time: {signal.timestamp_utc}
Severity: {signal.severity.upper()}
Price: {signal.value:.2f} EUR/MWh

Description: {signal.description}

ACTION: BESS charging opportunity at negative cost basis;
industrial demand response activation; verify renewable surplus.
──────────────────────────────────────────────────────
"""
    return MarketNote(
        note_date=str(signal.timestamp_utc)[:10] if signal.timestamp_utc else "",
        note_type="alert_negative",
        markets=[signal.market],
        content=content,
        linked_signals=[signal.id],
        confidence=signal.confidence,
        data_limitations="Real-time alert; analyst review still required.",
        status="draft",
    )


def generate_alerts_for_signals(signals: List[MarketSignal]) -> List[MarketNote]:
    """Generate alerts for all significant or critical signals."""
    alerts: List[MarketNote] = []
    for s in signals:
        if s.severity not in ("significant", "critical"):
            continue
        if s.signal_type == "spike":
            alerts.append(generate_spike_alert(s))
        elif s.signal_type == "negative_price":
            alerts.append(generate_negative_price_alert(s))
    return alerts
