"""Signal classification and enrichment.

The statistical layer produces raw MarketSignal objects; this module
optionally enriches them via LLM and ranks them for inclusion in notes.
"""
from __future__ import annotations

import json
import logging
from typing import Dict, List, Optional

from src.llm.client import get_llm
from src.llm.prompts import SYSTEM_PROMPT, SIGNAL_DETECTION_PROMPT
from src.storage.models import MarketSignal

logger = logging.getLogger(__name__)

SEVERITY_RANK = {"informational": 0, "notable": 1, "significant": 2, "critical": 3}


def signals_to_json(signals: List[MarketSignal]) -> str:
    return json.dumps([s.model_dump(mode="json") for s in signals], indent=2, default=str)


def rank_signals(signals: List[MarketSignal], top_n: Optional[int] = None) -> List[MarketSignal]:
    """Sort signals by severity (desc) then timestamp (desc)."""
    sorted_sigs = sorted(
        signals,
        key=lambda s: (SEVERITY_RANK.get(s.severity, 0), s.timestamp_utc or 0),
        reverse=True,
    )
    return sorted_sigs[:top_n] if top_n else sorted_sigs


def enrich_signals_with_llm(
    signals: List[MarketSignal], date: str, markets: List[str]
) -> List[MarketSignal]:
    """Optionally refine signals via LLM. Returns the same list if LLM unavailable."""
    if not signals:
        return signals
    llm = get_llm()
    if not llm.available:
        return signals

    signals_json = signals_to_json(signals)
    prompt = SIGNAL_DETECTION_PROMPT.format(
        date=date, markets=", ".join(markets), signals_json=signals_json
    )
    text = llm.complete(SYSTEM_PROMPT, prompt, max_tokens=2000, json_mode=True)
    if not text:
        return signals
    parsed = llm.parse_json_response(text)
    if not parsed or "signals" not in parsed:
        return signals
    # Build a lookup of original signals
    by_id = {s.id: s for s in signals}
    for entry in parsed["signals"]:
        sid = entry.get("id")
        if sid in by_id:
            # Update description and confidence if LLM provided
            if entry.get("description"):
                by_id[sid].description = entry["description"]
            if entry.get("severity") in SEVERITY_RANK:
                by_id[sid].severity = entry["severity"]
            if entry.get("confidence") in {"high", "medium", "low"}:
                by_id[sid].confidence = entry["confidence"]
    return list(by_id.values())


def top_events_summary(signals: List[MarketSignal], n: int = 3) -> List[MarketSignal]:
    """Return the top N highest-severity signals for the 'Top events' section."""
    return rank_signals(signals, top_n=n)
