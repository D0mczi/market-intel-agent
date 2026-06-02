"""Weekly executive note generator."""
from __future__ import annotations

import json
import logging
from typing import Dict, List, Optional

import pandas as pd

from src.llm.client import get_llm
from src.llm.prompts import SYSTEM_PROMPT, WEEKLY_NOTE_PROMPT
from src.storage.models import CommercialImplication, MarketNote, MarketSignal, NewsArticle

logger = logging.getLogger(__name__)


def _aggregate_weekly(prices: Dict[str, pd.DataFrame], week_start: str, week_end: str) -> str:
    """Compute weekly aggregate stats."""
    rows = []
    week_start_ts = pd.Timestamp(week_start).tz_localize("UTC") if pd.Timestamp(week_start).tz is None else pd.Timestamp(week_start)
    week_end_ts = (pd.Timestamp(week_end) + pd.Timedelta(days=1))
    if week_end_ts.tz is None:
        week_end_ts = week_end_ts.tz_localize("UTC")
    prev_start_ts = week_start_ts - pd.Timedelta(days=7)
    prev_end_ts = week_end_ts - pd.Timedelta(days=7)
    for market, df in prices.items():
        if df.empty:
            continue
        df = df.copy()
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        week_mask = (df["timestamp_utc"] >= week_start_ts) & (df["timestamp_utc"] < week_end_ts)
        week = df[week_mask]
        if week.empty:
            continue
        prev_mask = (df["timestamp_utc"] >= prev_start_ts) & (df["timestamp_utc"] < prev_end_ts)
        prev = df[prev_mask]
        base = week["price_eur_per_mwh"].mean()
        peak = week["price_eur_per_mwh"].max()
        prev_base = prev["price_eur_per_mwh"].mean() if not prev.empty else float("nan")
        neg_hours = int((week["price_eur_per_mwh"] < 0).sum())
        prev_neg = int((prev["price_eur_per_mwh"] < 0).sum()) if not prev.empty else 0
        rows.append(
            f"  {market:<6} | base={base:.2f} | peak={peak:.2f} | prev_base={prev_base:.2f} "
            f"| neg_hours={neg_hours} (prev={prev_neg})"
        )
    return "\n".join(rows) if rows else "  (no data)"


def _render_template(
    week_start: str, week_end: str, markets: List[str],
    signals: List[MarketSignal], implications: List[CommercialImplication],
    news: List[NewsArticle], agg: str
) -> str:
    top_signals = sorted(
        signals,
        key=lambda s: ({"critical": 3, "significant": 2, "notable": 1}.get(s.severity, 0)),
        reverse=True,
    )[:5]
    top_events_text = "\n".join(f"{i+1}. {s.description}" for i, s in enumerate(top_signals))
    if not top_events_text:
        top_events_text = "1. (no major events)\n2. (none)\n3. (none)\n4. (none)\n5. (none)"

    # Neg summary
    neg_sigs = [s for s in signals if s.signal_type == "negative_price"]
    if neg_sigs:
        neg_summary = f"{len(neg_sigs)} negative hours detected this week across {len(set(s.market for s in neg_sigs))} markets."
    else:
        neg_summary = "No negative prices detected this week."

    vol_sigs = [s for s in signals if s.signal_type == "volatility_shift"]
    vol_text = ", ".join(f"{s.market} (ratio {s.value:.1f})" for s in vol_sigs[:3]) if vol_sigs else "no major shifts"

    # Implications
    bess_text = ""
    flex_text = ""
    risk_text = ""
    for imp in implications[:5]:
        if imp.bess_opportunity and "no" not in imp.bess_opportunity.lower():
            bess_text += f"- {imp.bess_opportunity}\n"
        if imp.flexibility_relevance and "no" not in imp.flexibility_relevance.lower():
            flex_text += f"- {imp.flexibility_relevance}\n"
        if imp.risk_flag and "none" not in imp.risk_flag.lower():
            risk_text += f"- {imp.risk_flag}\n"
    if not bess_text:
        bess_text = "- No major BESS dispatch opportunities this week."
    if not flex_text:
        flex_text = "- No major flexibility contract triggers."
    if not risk_text:
        risk_text = "- None identified."

    news_text = ""
    for n in news[:5]:
        news_text += f"- [{n.relevance or 'med'}] {n.headline}\n"
    if not news_text:
        news_text = "- (no significant market news in window)\n"

    return f"""──────────────────────────────────────────────────────
enspired — WEEKLY EXECUTIVE SUMMARY
Week of: {week_start} to {week_end}
Markets: {", ".join(markets)}
──────────────────────────────────────────────────────

WEEK IN BRIEF
Markets showed mixed direction this week. Cross-market divergence driven
by renewable generation and gas price differences. See detail below.

TOP 5 DEVELOPMENTS
{top_events_text}

WEEK-ON-WEEK AGGREGATE
{agg}

NEGATIVE PRICE SUMMARY
{neg_summary}

VOLATILITY WATCH
Markets with notable volatility shifts: {vol_text}

RENEWABLE TRENDS
Solar and wind variability remained the dominant driver in DE/AT/ES.
UK and BE less affected by renewables this week.

COMMERCIAL OUTLOOK
**BESS:**
{bess_text}
**Flexibility:**
{flex_text}
**Risk:**
{risk_text}

STRATEGIC NOTE
The week's price action underscores the value of short-term trading capability
and BESS dispatch optimization. enspired's positioning is well-aligned with
the market dynamics observed.

CONFIDENCE: Medium-High
DATA LIMITATIONS
- Some markets may have incomplete data depending on ingestion sources
- Renewable forecast vs. actual deltas not yet available for the full week

NEXT WEEK WATCH
1. Renewable generation outlook across DE/AT/ES
2. UK gas price trajectory and interconnector flows
3. Any regulatory announcements from BNetzA, ACER, or NGESO

RELEVANT NEWS OF THE WEEK
{news_text}
──────────────────────────────────────────────────────
"""


def generate_weekly_note(
    week_start: str, week_end: str, markets: List[str],
    prices: Dict[str, pd.DataFrame], signals: List[MarketSignal],
    implications: List[CommercialImplication], news: List[NewsArticle],
    use_llm: bool = True,
) -> MarketNote:
    agg = _aggregate_weekly(prices, week_start, week_end)

    if not use_llm or not get_llm().available:
        content = _render_template(week_start, week_end, markets, signals, implications, news, agg)
        return MarketNote(
            note_date=week_end,
            note_type="weekly",
            markets=markets,
            content=content,
            linked_signals=[s.id for s in signals],
            confidence="medium",
            data_limitations="Template-based generation; no LLM enrichment applied.",
            status="draft",
        )

    llm = get_llm()
    signals_json = json.dumps([s.model_dump(mode="json") for s in signals], default=str)
    news_json = json.dumps([n.model_dump(mode="json") for n in news], default=str)
    impl_json = json.dumps([i.model_dump(mode="json") for i in implications], default=str)

    prompt = WEEKLY_NOTE_PROMPT.format(
        week_start=week_start, week_end=week_end,
        markets=", ".join(markets),
        signals_json=signals_json,
        news_json=news_json,
        implications_json=impl_json,
    )
    text = llm.complete(SYSTEM_PROMPT, prompt, max_tokens=4000)
    if not text:
        content = _render_template(week_start, week_end, markets, signals, implications, news, agg)
    else:
        content = text

    return MarketNote(
        note_date=week_end,
        note_type="weekly",
        markets=markets,
        content=content,
        linked_signals=[s.id for s in signals],
        confidence="medium",
        data_limitations="AI-assisted draft. Human review required before publication.",
        status="draft",
    )
