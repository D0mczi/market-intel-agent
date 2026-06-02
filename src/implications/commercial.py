"""Commercial implication engine for BESS and flexibility providers.

Uses the LLM to translate market signals into business-relevant
implications. Falls back to a rule-based template if no LLM is available.
"""
from __future__ import annotations

import json
import logging
from typing import List, Optional

from src.llm.client import get_llm
from src.llm.prompts import SYSTEM_PROMPT, COMMERCIAL_IMPLICATION_PROMPT
from src.storage.models import CommercialImplication, MarketSignal, NewsArticle

logger = logging.getLogger(__name__)


# Rule-based fallback templates
def _rule_based_implication(signal: MarketSignal) -> CommercialImplication:
    if signal.signal_type == "negative_price":
        v = signal.value or 0
        # Rough BESS revenue estimate for 2h cycle
        # Assume charging cost = v (negative = paid to charge), discharge value ~80 EUR/MWh
        discharge_value = 80
        cycle_revenue = (discharge_value - v) * 2
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity=(
                f"Charging window at {v:.2f} EUR/MWh — implied 2h BESS cycle revenue ~{cycle_revenue:.0f} EUR/MW"
                " against evening peak discharge."
            ),
            flexibility_relevance=(
                "Industrial demand response can monetize by absorbing load at negative prices."
            ),
            trading_implication=(
                "Long position overnight / short morning peak; monitor intraday for additional cycling."
            ),
            risk_flag=(
                "Negative prices can compress spark spreads for thermal — check forward curve."
            ),
            revenue_estimate=f"~{cycle_revenue:.0f} EUR/MW per cycle (2h BESS)",
            confidence="medium",
            structural_vs_transient="transient",
        )
    if signal.signal_type == "spike":
        v = signal.value or 0
        peak_revenue = v * 2
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity=(
                f"Discharge during peak at {v:.2f} EUR/MWh — implied 2h BESS revenue ~{peak_revenue:.0f} EUR/MW."
            ),
            flexibility_relevance=(
                "Peak-shaving contracts triggered; DR participants monetizing."
            ),
            trading_implication=(
                "Short exposure during peak window; consider capturing spread from intraday low."
            ),
            risk_flag=(
                "Sustained spikes may indicate supply tightness — review capacity availability."
            ),
            revenue_estimate=f"~{peak_revenue:.0f} EUR/MW per cycle (2h BESS)",
            confidence="medium",
            structural_vs_transient="transient",
        )
    if signal.signal_type == "volatility_shift":
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity="Increased volatility typically widens spread capture envelope.",
            flexibility_relevance="More flexibility contract trigger opportunities.",
            trading_implication="Wider intraday ranges favor active trading strategies.",
            risk_flag="Sustained volatility shifts may indicate market structure change.",
            revenue_estimate="Variable — depends on duration.",
            confidence="low",
            structural_vs_transient="unclear",
        )
    if signal.signal_type == "renewable_surge":
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity="Surplus renewable generation can be stored for later discharge.",
            flexibility_relevance="Curtailment risk event — flexibility providers may be called.",
            trading_implication="Expect price pressure in this hour; short intraday exposure.",
            risk_flag="High renewable output can drive negative prices — see negative_price signals.",
            revenue_estimate="Variable.",
            confidence="medium",
            structural_vs_transient="transient",
        )
    if signal.signal_type == "demand_drop":
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity="Lower demand + similar supply = lower prices, less cycling value.",
            flexibility_relevance="Demand response may be called; check DR portfolio.",
            trading_implication="Expect softer prices; reduce long exposure.",
            risk_flag="Persistent demand drops can erode baseload economics.",
            revenue_estimate="Reduced.",
            confidence="low",
            structural_vs_transient="transient",
        )
    if signal.signal_type == "correlation_break":
        return CommercialImplication(
            signal_id=signal.id,
            bess_opportunity="Cross-market spread deviation creates arbitrage-like opportunities.",
            flexibility_relevance="Interconnector flows may shift — monitor capacity allocation.",
            trading_implication="Review cross-border positioning; spread may revert.",
            risk_flag="Persistent divergence could indicate transmission constraint.",
            revenue_estimate="Variable.",
            confidence="low",
            structural_vs_transient="unclear",
        )
    # Default
    return CommercialImplication(
        signal_id=signal.id,
        bess_opportunity="Monitor for follow-on signals.",
        flexibility_relevance="No specific flexibility trigger identified.",
        trading_implication="No specific trading action recommended.",
        risk_flag="None.",
        revenue_estimate="Not quantified.",
        confidence="low",
        structural_vs_transient="unclear",
    )


def generate_implications(
    signals: List[MarketSignal],
    news: Optional[List[NewsArticle]] = None,
    date: str = "",
    context: str = "",
    use_llm: bool = True,
) -> List[CommercialImplication]:
    """Generate commercial implications for each notable-or-higher severity signal."""
    news = news or []
    filtered = [s for s in signals if s.severity in ("notable", "significant", "critical")]

    if not filtered:
        return []

    if not use_llm:
        return [_rule_based_implication(s) for s in filtered]

    llm = get_llm()
    if not llm.available:
        logger.info("LLM not available — using rule-based commercial implications.")
        return [_rule_based_implication(s) for s in filtered]

    signals_json = json.dumps([s.model_dump(mode="json") for s in filtered], default=str)
    news_json = json.dumps([n.model_dump(mode="json") for n in news], default=str)
    prompt = COMMERCIAL_IMPLICATION_PROMPT.format(
        signals_json=signals_json,
        news_json=news_json,
        context=context or "European day-ahead markets; BESS and flexibility focus.",
        date=date,
    )
    text = llm.complete(SYSTEM_PROMPT, prompt, max_tokens=2500, json_mode=True)
    if not text:
        return [_rule_based_implication(s) for s in filtered]
    parsed = llm.parse_json_response(text)
    if not parsed or "implications" not in parsed:
        return [_rule_based_implication(s) for s in filtered]

    out: List[CommercialImplication] = []
    for entry in parsed["implications"]:
        try:
            out.append(CommercialImplication(**entry))
        except Exception as e:
            logger.warning("Failed to parse implication entry: %s — %s", entry, e)
    # Fill any missing signals with rule-based fallback
    seen_ids = {i.signal_id for i in out}
    for s in filtered:
        if s.id not in seen_ids:
            out.append(_rule_based_implication(s))
    return out
