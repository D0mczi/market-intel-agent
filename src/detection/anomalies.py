"""Anomaly detection: spikes, negative prices, volatility shifts, correlations, renewables."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.storage.models import MarketSignal

logger = logging.getLogger(__name__)


# Thresholds
SPIKE_ZSCORE = 2.0
SPIKE_PRICE_ABS = 200.0
NEGATIVE_PRICE = 0.0
VOLATILITY_RATIO = 1.5
RENEWABLE_PCTL_HIGH = 90
DEMAND_PCTL_LOW = 10
SPREAD_ZSCORE = 2.0
MIN_ROLLING_DAYS = 30


def _gen_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def detect_negative_prices(
    prices_df: pd.DataFrame, market: str, lookback_days: int = 30
) -> List[MarketSignal]:
    """Flag any hour where day-ahead price < 0 EUR/MWh."""
    if prices_df.empty:
        return []
    df = prices_df.copy()
    if "timestamp_utc" not in df.columns:
        return []
    df = df.sort_values("timestamp_utc")
    sigs: List[MarketSignal] = []
    for _, row in df.iterrows():
        price = row["price_eur_per_mwh"]
        ts = row["timestamp_utc"]
        if price < NEGATIVE_PRICE:
            if price < -50:
                sev = "critical"
            elif price < -20:
                sev = "significant"
            else:
                sev = "notable"
            sigs.append(MarketSignal(
                id=_gen_id("NEG"),
                signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
                signal_type="negative_price",
                market=market,
                timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
                value=float(price),
                severity=sev,
                statistical_context=f"{price:.2f} EUR/MWh at {ts}",
                description=f"Negative day-ahead price of {price:.2f} EUR/MWh in {market}.",
                confidence="high",
            ))
    return sigs


def detect_spikes(
    prices_df: pd.DataFrame, market: str, lookback_days: int = 30
) -> List[MarketSignal]:
    """Flag hours where price > 2σ above the rolling 30-day mean (and > 200 EUR/MWh)."""
    if prices_df.empty or len(prices_df) < 24 * 7:
        return []
    df = prices_df.copy().sort_values("timestamp_utc").reset_index(drop=True)
    df["hour"] = pd.to_datetime(df["timestamp_utc"]).dt.hour

    # Use last 30d as rolling reference
    window = df.tail(24 * lookback_days)
    overall_mean = window["price_eur_per_mwh"].mean()
    overall_std = window["price_eur_per_mwh"].std()
    if overall_std == 0:
        return []

    sigs: List[MarketSignal] = []
    for _, row in df.iterrows():
        price = row["price_eur_per_mwh"]
        z = (price - overall_mean) / overall_std
        if z > SPIKE_ZSCORE and price > SPIKE_PRICE_ABS:
            sev = "critical" if z > 3.0 or price > 400 else "notable"
            ts = row["timestamp_utc"]
            sigs.append(MarketSignal(
                id=_gen_id("SPIKE"),
                signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
                signal_type="spike",
                market=market,
                timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
                value=float(price),
                severity=sev,
                statistical_context=f"z={z:.2f} vs 30d mean {overall_mean:.1f} (std {overall_std:.1f})",
                description=f"Price spike of {price:.2f} EUR/MWh in {market}.",
                confidence="high",
                z_score=float(z),
            ))
    return sigs


def detect_volatility_shift(
    prices_df: pd.DataFrame, market: str
) -> List[MarketSignal]:
    """Compare 7d std to prior 7d std; flag if ratio > 1.5."""
    if prices_df.empty or len(prices_df) < 24 * 14:
        return []
    df = prices_df.copy().sort_values("timestamp_utc").reset_index(drop=True)
    recent = df.tail(24 * 7)["price_eur_per_mwh"]
    prior = df.iloc[-24 * 14:-24 * 7]["price_eur_per_mwh"]
    recent_std = float(recent.std())
    prior_std = float(prior.std())
    if prior_std == 0:
        return []
    ratio = recent_std / prior_std
    if ratio > VOLATILITY_RATIO:
        ts = df["timestamp_utc"].iloc[-1]
        return [MarketSignal(
            id=_gen_id("VOL"),
            signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
            signal_type="volatility_shift",
            market=market,
            timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
            value=round(recent_std, 2),
            severity="notable",
            statistical_context=f"7d std {recent_std:.1f} vs prior 7d {prior_std:.1f} (ratio {ratio:.2f})",
            description=f"Volatility in {market} increased {ratio:.1f}x week-over-week.",
            confidence="medium",
        )]
    return []


def detect_renewable_surge(
    gen_df: pd.DataFrame, market: str
) -> List[MarketSignal]:
    """Flag hours where solar or wind > 90th percentile of same-hour history."""
    if gen_df.empty or len(gen_df) < 24 * 14:
        return []
    df = gen_df.copy()
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    df = df.sort_values("timestamp_utc").reset_index(drop=True)
    sigs: List[MarketSignal] = []
    for tech in df["technology"].unique():
        sub = df[df["technology"] == tech].copy()
        if len(sub) < 24 * 7:
            continue
        sub["hour"] = sub["timestamp_utc"].dt.hour
        p90 = sub["generation_mw"].quantile(0.90)
        # Only look at last 24h
        for _, row in sub.tail(24).iterrows():
            if row["generation_mw"] > p90:
                ts = row["timestamp_utc"]
                sigs.append(MarketSignal(
                    id=_gen_id("REN"),
                    signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
                    signal_type="renewable_surge",
                    market=market,
                    timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
                    value=float(row["generation_mw"]),
                    severity="notable",
                    statistical_context=f"{tech} {row['generation_mw']:.0f} MW > 90th pctl ({p90:.0f} MW)",
                    description=f"{tech} generation surge in {market}.",
                    confidence="medium",
                ))
    return sigs


def detect_demand_drop(
    load_df: pd.DataFrame, market: str
) -> List[MarketSignal]:
    """Flag hours where load < 10th percentile of same-hour history."""
    if load_df.empty or len(load_df) < 24 * 14:
        return []
    df = load_df.copy()
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    df = df.sort_values("timestamp_utc").reset_index(drop=True)
    p10 = df["load_mw"].quantile(0.10)
    sigs: List[MarketSignal] = []
    for _, row in df.tail(24).iterrows():
        if row["load_mw"] < p10:
            ts = row["timestamp_utc"]
            sigs.append(MarketSignal(
                id=_gen_id("DEM"),
                signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
                signal_type="demand_drop",
                market=market,
                timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
                value=float(row["load_mw"]),
                severity="notable",
                statistical_context=f"load {row['load_mw']:.0f} MW < 10th pctl ({p10:.0f} MW)",
                description=f"Demand drop in {market}.",
                confidence="medium",
            ))
    return sigs


def detect_spread_anomaly(
    prices_a: pd.DataFrame, prices_b: pd.DataFrame, market_a: str, market_b: str
) -> List[MarketSignal]:
    """Detect cross-market spread deviations."""
    if prices_a.empty or prices_b.empty:
        return []
    a = prices_a[["timestamp_utc", "price_eur_per_mwh"]].rename(columns={"price_eur_per_mwh": "a"})
    b = prices_b[["timestamp_utc", "price_eur_per_mwh"]].rename(columns={"price_eur_per_mwh": "b"})
    merged = pd.merge(a, b, on="timestamp_utc", how="inner").sort_values("timestamp_utc")
    if len(merged) < 24 * 14:
        return []
    merged["spread"] = merged["a"] - merged["b"]
    mean_s = merged["spread"].mean()
    std_s = merged["spread"].std()
    if std_s == 0:
        return []
    sigs: List[MarketSignal] = []
    for _, row in merged.tail(24).iterrows():
        z = (row["spread"] - mean_s) / std_s
        if abs(z) > SPREAD_ZSCORE:
            ts = row["timestamp_utc"]
            sigs.append(MarketSignal(
                id=_gen_id("SPRD"),
                signal_date=ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10],
                signal_type="correlation_break",
                market=f"{market_a}-{market_b}",
                timestamp_utc=ts if isinstance(ts, datetime) else pd.Timestamp(ts).to_pydatetime(),
                value=round(float(row["spread"]), 2),
                severity="notable" if abs(z) < 3.0 else "significant",
                statistical_context=f"spread {row['spread']:.1f}, z={z:.2f} vs 30d mean {mean_s:.1f}",
                description=f"Cross-market spread deviation between {market_a} and {market_b}.",
                confidence="medium",
                z_score=round(float(z), 2),
            ))
    return sigs


def detect_all(
    prices: Dict[str, pd.DataFrame],
    load: Optional[Dict[str, pd.DataFrame]] = None,
    generation: Optional[Dict[str, pd.DataFrame]] = None,
) -> List[MarketSignal]:
    """Run all detectors across markets and return deduplicated signals."""
    load = load or {}
    generation = generation or {}
    all_signals: List[MarketSignal] = []

    for market, df in prices.items():
        all_signals += detect_negative_prices(df, market)
        all_signals += detect_spikes(df, market)
        all_signals += detect_volatility_shift(df, market)
        if market in load:
            all_signals += detect_demand_drop(load[market], market)
        if market in generation:
            all_signals += detect_renewable_surge(generation[market], market)

    markets = list(prices.keys())
    for i, ma in enumerate(markets):
        for mb in markets[i + 1:]:
            all_signals += detect_spread_anomaly(prices[ma], prices[mb], ma, mb)

    return all_signals


def deduplicate_signals(signals: List[MarketSignal]) -> List[MarketSignal]:
    """Remove duplicate signals (same type, market, timestamp)."""
    seen = set()
    out = []
    for s in signals:
        key = (s.signal_type, s.market, s.timestamp_utc, s.signal_date)
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out
