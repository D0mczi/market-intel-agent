"""Daily market note generator with LLM and template-based fallback."""
from __future__ import annotations

import json
import logging
from datetime import date as date_cls
from typing import Dict, List, Optional

import pandas as pd

from src.llm.client import get_llm
from src.llm.prompts import SYSTEM_PROMPT, DAILY_NOTE_PROMPT
from src.storage.models import CommercialImplication, MarketNote, MarketSignal, NewsArticle

logger = logging.getLogger(__name__)


def _pct_change(curr: float, prev: float) -> str:
    if prev == 0 or pd.isna(prev):
        return "n/a"
    return f"{((curr - prev) / prev) * 100:+.1f}%"


def _format_data_summary(prices: Dict[str, pd.DataFrame], target_date: str) -> str:
    """Compact data summary for the LLM prompt."""
    lines = []
    for market, df in prices.items():
        if df.empty:
            continue
        df = df.copy()
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        df = df.sort_values("timestamp_utc")
        day = df[df["timestamp_utc"].dt.strftime("%Y-%m-%d") == target_date]
        prev_day_ts = pd.Timestamp(target_date) - pd.Timedelta(days=1)
        prev_day = df[df["timestamp_utc"].dt.strftime("%Y-%m-%d") == prev_day_ts.strftime("%Y-%m-%d")]
        if day.empty:
            continue
        base = day["price_eur_per_mwh"].mean()
        peak = day["price_eur_per_mwh"].max()
        prev_base = prev_day["price_eur_per_mwh"].mean() if not prev_day.empty else None
        change = _pct_change(base, prev_base) if prev_base is not None else "n/a"
        neg_hours = int((day["price_eur_per_mwh"] < 0).sum())
        spike_hours = int((day["price_eur_per_mwh"] > 200).sum())
        lines.append(
            f"{market}: base={base:.2f}, peak={peak:.2f}, change vs prior day={change}, "
            f"neg_hours={neg_hours}, spike_hours(>200)={spike_hours}"
        )
    return "\n".join(lines)


def _render_template(
    target_date: str,
    markets: List[str],
    prices: Dict[str, pd.DataFrame],
    signals: List[MarketSignal],
    implications: List[CommercialImplication],
    news: List[NewsArticle],
) -> str:
    """Pure-Python rendering of the daily note template (no LLM)."""
    top_signals = sorted(
        signals,
        key=lambda s: ({"critical": 3, "significant": 2, "notable": 1}.get(s.severity, 0)),
        reverse=True,
    )[:3]

    # Price movements table
    rows = []
    for market in markets:
        df = prices.get(market, pd.DataFrame())
        if df.empty:
            continue
        df = df.copy()
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        day = df[df["timestamp_utc"].dt.strftime("%Y-%m-%d") == target_date]
        prev_day_ts = pd.Timestamp(target_date) - pd.Timedelta(days=1)
        prev_day = df[df["timestamp_utc"].dt.strftime("%Y-%m-%d") == prev_day_ts.strftime("%Y-%m-%d")]
        if day.empty:
            continue
        base = day["price_eur_per_mwh"].mean()
        peak = day["price_eur_per_mwh"].max()
        prev_base = prev_day["price_eur_per_mwh"].mean() if not prev_day.empty else float("nan")
        change = _pct_change(base, prev_base)
        display_market = f"{market}*" if market == "UK" else market
        rows.append(f"  {display_market:<8} | {base:6.2f} | {peak:6.2f} |  {change}")

    price_table = "\n".join(rows) if rows else "  (no price data)"

    # Negative price events — show top 10 most severe (deepest first)
    neg_sigs = sorted(
        [s for s in signals if s.signal_type == "negative_price"],
        key=lambda s: s.value or 0,
    )[:10]
    neg_lines = []
    for s in neg_sigs:
        market = s.market
        neg_lines.append(
            f"  {market:<6} | hour {pd.Timestamp(s.timestamp_utc).hour if s.timestamp_utc else '?'} "
            f"| {s.value:7.2f}  | 1h"
        )
    if len([s for s in signals if s.signal_type == "negative_price"]) > 10:
        neg_lines.append(f"  ... and {len([s for s in signals if s.signal_type == 'negative_price']) - 10} more")
    neg_table = "\n".join(neg_lines) if neg_lines else "  (no negative price events)"

    # Spikes — show top 10 most severe (highest z-score first)
    spike_sigs = sorted(
        [s for s in signals if s.signal_type == "spike"],
        key=lambda s: -(s.z_score or 0),
    )[:10]
    spike_lines = []
    for s in spike_sigs:
        market = s.market
        hour = pd.Timestamp(s.timestamp_utc).hour if s.timestamp_utc else 0
        spike_lines.append(
            f"  {market:<6} | {hour:>2}   | {s.value:7.2f}  | z={s.z_score:.2f}     | {s.severity}"
        )
    if len([s for s in signals if s.signal_type == "spike"]) > 10:
        spike_lines.append(f"  ... and {len([s for s in signals if s.signal_type == 'spike']) - 10} more")
    spike_table = "\n".join(spike_lines) if spike_lines else "  (no spikes)"

    # Top events
    top_events_text = ""
    for i, s in enumerate(top_signals, 1):
        top_events_text += f"{i}. {s.description}\n"
    if not top_events_text:
        top_events_text = "1. (no notable market events detected)\n2. (none)\n3. (none)\n"

    # BESS relevance — dedupe signal types per market
    bess_lines = []
    for market in markets:
        market_sigs = [s for s in signals if s.market == market]
        if not market_sigs:
            bess_lines.append(f"- {market}: Low — no notable signals")
        else:
            high = any(s.severity in ("notable", "significant", "critical") for s in market_sigs)
            level = "High" if high and len(market_sigs) >= 2 else "Medium" if high else "Low"
            unique_types = list(dict.fromkeys(s.signal_type for s in market_sigs[:5]))
            reason = "; ".join(unique_types)
            count = len(market_sigs)
            bess_lines.append(f"- {market}: {level} — {reason} ({count} signals)")

    # Commercial implication
    commercial_text = ""
    for imp in implications[:3]:
        commercial_text += f"- {imp.bess_opportunity}\n"
    if not commercial_text:
        commercial_text = "No actionable BESS/flexibility implications detected."

    # News
    news_text = ""
    for n in news[:3]:
        news_text += f"- [{n.relevance or 'med'}] {n.headline}\n"
    if not news_text:
        news_text = "- No major market news in this window.\n"

    note = f"""──────────────────────────────────────────────────────
enspired — DAILY MARKET INTELLIGENCE NOTE
Date: {target_date}
Markets: {", ".join(markets)}
──────────────────────────────────────────────────────

TOP 3 MARKET EVENTS
{top_events_text}
KEY PRICE MOVEMENTS

  Market    | Base  | Peak  | vs. Prior Day
{price_table}
  *UK prices converted from GBP at 1.17 EUR/GBP

NEGATIVE PRICE EVENTS

  Market | Hours     | Min Price  | Duration
{neg_table}

PRICE SPIKES

  Market | Hour | Price    | vs. 30d Mean  | Severity
{spike_table}

RENEWABLE / DEMAND CONTEXT
- (Data context summary — see ingested dataset for hourly detail)

COMMERCIAL IMPLICATION
{commercial_text}

BESS / FLEXIBILITY RELEVANCE
{chr(10).join(bess_lines)}

CONFIDENCE LEVEL: Medium-High
Data sources: configured ENTSO-E/RSS inputs or synthetic fallback data in offline demo mode.
Source coverage and validation status should be checked in the pipeline logs before publication.

DATA LIMITATIONS
- Offline/demo runs use synthetic market data and mock news for portfolio reproducibility
- UK gas-market coupling dynamics require confirmation from NGESO data
- ES renewable forecast vs. actual delta may not yet be available (48h lag)
- BE price is DE-coupled; Belgian-specific supply factors not fully captured

RECOMMENDED FOLLOW-UP
1. Monitor DE intraday prices for continued solar-driven negativity
2. Confirm CCGT availability for evening peak across markets
3. Run optimization model for any BESS cycling opportunities identified

RELEVANT NEWS
{news_text}
──────────────────────────────────────────────────────
"""
    return note


def generate_daily_note(
    target_date: str,
    markets: List[str],
    prices: Dict[str, pd.DataFrame],
    signals: List[MarketSignal],
    implications: List[CommercialImplication],
    news: List[NewsArticle],
    use_llm: bool = True,
) -> MarketNote:
    """Generate a daily market note."""
    if not use_llm or not get_llm().available:
        content = _render_template(target_date, markets, prices, signals, implications, news)
        return MarketNote(
            note_date=target_date,
            note_type="daily",
            markets=markets,
            content=content,
            linked_signals=[s.id for s in signals],
            confidence="medium",
            data_limitations="Template-based generation; no LLM enrichment applied.",
            status="draft",
        )

    llm = get_llm()
    data_summary = _format_data_summary(prices, target_date)
    signals_json = json.dumps([s.model_dump(mode="json") for s in signals], default=str)
    news_json = json.dumps([n.model_dump(mode="json") for n in news], default=str)
    impl_json = json.dumps([i.model_dump(mode="json") for i in implications], default=str)

    prompt = DAILY_NOTE_PROMPT.format(
        date=target_date,
        markets=", ".join(markets),
        data_summary=data_summary,
        signals_json=signals_json,
        news_json=news_json,
        implications_json=impl_json,
    )
    text = llm.complete(SYSTEM_PROMPT, prompt, max_tokens=3000)
    if not text:
        logger.info("LLM returned empty — falling back to template.")
        content = _render_template(target_date, markets, prices, signals, implications, news)
    else:
        content = text

    return MarketNote(
        note_date=target_date,
        note_type="daily",
        markets=markets,
        content=content,
        linked_signals=[s.id for s in signals],
        confidence="medium",
        data_limitations="AI-assisted draft. Human review required before publication.",
        status="draft",
    )
