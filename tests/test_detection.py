"""Test the anomaly detection logic."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.detection import (  # noqa: E402
    detect_negative_prices,
    detect_spikes,
    detect_volatility_shift,
    detect_demand_drop,
    detect_renewable_surge,
    detect_spread_anomaly,
    detect_all,
    deduplicate_signals,
)


def make_prices(market: str, n: int = 24 * 35, base: float = 50.0, vol: float = 10.0, seed: int = 1):
    rng = np.random.default_rng(seed)
    hours = pd.date_range(end=datetime.utcnow().replace(minute=0, second=0, microsecond=0), periods=n, freq="h", tz="UTC")
    return pd.DataFrame({
        "timestamp_utc": hours,
        "market": market,
        "price_eur_per_mwh": base + rng.normal(0, vol, n),
        "source": "TEST",
    })


def test_detect_negative_prices_finds_known_event():
    df = make_prices("DE")
    df.loc[df.index[100], "price_eur_per_mwh"] = -30.0
    sigs = detect_negative_prices(df, "DE")
    assert any(s.value == -30.0 for s in sigs)
    assert all(s.signal_type == "negative_price" for s in sigs)


def test_detect_spikes_flags_high_outlier():
    df = make_prices("DE", n=24 * 35, base=50.0, vol=5.0)
    df.loc[df.index[800], "price_eur_per_mwh"] = 350.0
    sigs = detect_spikes(df, "DE")
    assert any(s.value == 350.0 for s in sigs)


def test_detect_volatility_shift():
    df = make_prices("ES", n=24 * 21, vol=2.0)
    # Make second half much more volatile
    df.loc[df.index[24 * 14:], "price_eur_per_mwh"] += np.random.default_rng(2).normal(0, 25, 24 * 7)
    sigs = detect_volatility_shift(df, "ES")
    assert len(sigs) >= 1
    assert sigs[0].signal_type == "volatility_shift"


def test_detect_all_runs_clean():
    prices = {m: make_prices(m) for m in ["DE", "AT", "BE", "ES", "UK"]}
    signals = detect_all(prices)
    assert isinstance(signals, list)
    for s in signals:
        assert s.id
        assert s.market in prices
        assert s.signal_type in {
            "spike", "negative_price", "volatility_shift",
            "renewable_surge", "demand_drop", "correlation_break"
        }


def test_deduplicate_signals():
    from src.storage.models import MarketSignal
    sig = MarketSignal(
        id="X1", signal_date="2025-01-01", signal_type="spike", market="DE",
        value=100.0, severity="notable", description="test", confidence="high"
    )
    out = deduplicate_signals([sig, sig, sig])
    assert len(out) == 1
