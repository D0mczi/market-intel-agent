"""Anomaly detection — price spikes, negative prices, volatility, renewables, demand, spreads."""
from src.detection.anomalies import (
    detect_negative_prices,
    detect_spikes,
    detect_volatility_shift,
    detect_renewable_surge,
    detect_demand_drop,
    detect_spread_anomaly,
    detect_all,
    deduplicate_signals,
)

__all__ = [
    "detect_negative_prices",
    "detect_spikes",
    "detect_volatility_shift",
    "detect_renewable_surge",
    "detect_demand_drop",
    "detect_spread_anomaly",
    "detect_all",
    "deduplicate_signals",
]
