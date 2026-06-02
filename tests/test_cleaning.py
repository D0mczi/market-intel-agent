"""Test the data cleaning layer."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.cleaning import (  # noqa: E402
    clean_prices, clean_load, clean_generation,
    normalize_timestamps, DataQualityReport,
)


def test_normalize_timestamps_handles_naive():
    df = pd.DataFrame({
        "timestamp_utc": ["2025-01-01 00:00:00", "2025-01-01 01:00:00"],
        "price_eur_per_mwh": [10.0, 20.0],
    })
    out = normalize_timestamps(df, "timestamp_utc")
    assert out["timestamp_utc"].dt.tz is not None


def test_clean_prices_removes_nan():
    df = pd.DataFrame({
        "timestamp_utc": pd.date_range("2025-01-01", periods=100, freq="h", tz="UTC"),
        "market": "DE",
        "price_eur_per_mwh": list(range(100)),  # 0..99, all valid
        "source": "TEST",
    })
    df.loc[df.index[5], "price_eur_per_mwh"] = np.nan
    df.loc[df.index[10], "price_eur_per_mwh"] = np.nan
    cleaned, report = clean_prices(df, "DE")
    assert len(cleaned) == 98
    assert report.quality_score in {"high", "medium"}


def test_clean_prices_removes_out_of_bounds():
    df = pd.DataFrame({
        "timestamp_utc": pd.date_range("2025-01-01", periods=5, freq="h", tz="UTC"),
        "market": "DE",
        "price_eur_per_mwh": [10.0, 20.0, 20_000.0, 30.0, 40.0],
        "source": "TEST",
    })
    cleaned, _ = clean_prices(df, "DE")
    assert 20_000.0 not in cleaned["price_eur_per_mwh"].values


def test_clean_load_reports_empty():
    df = pd.DataFrame(columns=["timestamp_utc", "market", "load_mw", "source"])
    cleaned, report = clean_load(df, "DE")
    assert report.quality_score == "low"
    assert cleaned.empty
