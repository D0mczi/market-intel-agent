"""Data cleaning and validation."""
from __future__ import annotations

import logging
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class DataQualityReport(BaseModel):
    market: str
    field: str
    quality_score: str  # high | medium | low
    issues: List[Dict] = []
    recommendation: str = "proceed"
    coverage_pct: float = 100.0
    rows_total: int = 0
    rows_valid: int = 0


def normalize_timestamps(df: pd.DataFrame, col: str = "timestamp_utc") -> pd.DataFrame:
    """Ensure all timestamps are tz-aware UTC."""
    if col not in df.columns:
        return df
    df = df.copy()
    df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    return df.dropna(subset=[col])


def detect_outliers_iqr(series: pd.Series, factor: float = 3.0) -> pd.Series:
    """Return boolean mask of IQR outliers."""
    q1 = series.quantile(0.25)
    q3 = series.quantile(0.75)
    iqr = q3 - q1
    return (series < q1 - factor * iqr) | (series > q3 + factor * iqr)


def clean_prices(
    df: pd.DataFrame, market: str, lookback_days: int = 30
) -> Tuple[pd.DataFrame, DataQualityReport]:
    """Clean day-ahead price data and return a quality report."""
    if df.empty:
        return df, DataQualityReport(
            market=market, field="price", quality_score="low",
            issues=[{"type": "empty"}], recommendation="halt_and_investigate",
        )

    df = normalize_timestamps(df, "timestamp_utc")
    df = df.sort_values("timestamp_utc").drop_duplicates(subset=["timestamp_utc"])

    issues: List[Dict] = []
    rows_total = len(df)
    rows_valid = rows_total
    coverage_pct = 100.0

    # Check for missing hours
    if not df.empty:
        full_range = pd.date_range(
            df["timestamp_utc"].min(), df["timestamp_utc"].max(), freq="h", tz="UTC"
        )
        expected = len(full_range)
        actual = df["timestamp_utc"].nunique()
        coverage_pct = round(100.0 * actual / max(expected, 1), 2)
        if coverage_pct < 95.0:
            issues.append({
                "type": "missing_hours",
                "expected": expected, "actual": actual,
                "coverage_pct": coverage_pct,
            })

    # Remove NaN/inf in price
    nan_mask = df["price_eur_per_mwh"].isna() | np.isinf(df["price_eur_per_mwh"])
    if nan_mask.any():
        issues.append({"type": "nan_or_inf", "count": int(nan_mask.sum())})
        rows_valid -= int(nan_mask.sum())
        df = df[~nan_mask]

    # Sanity bounds
    absurd = (df["price_eur_per_mwh"] < -500) | (df["price_eur_per_mwh"] > 5000)
    if absurd.any():
        issues.append({"type": "out_of_bounds", "count": int(absurd.sum())})
        rows_valid -= int(absurd.sum())
        df = df[~absurd]

    # Quality score
    if coverage_pct < 80 or rows_valid / max(rows_total, 1) < 0.9:
        score = "low"
        rec = "halt_and_investigate"
    elif coverage_pct < 95 or rows_valid / max(rows_total, 1) < 0.98:
        score = "medium"
        rec = "proceed_with_caveats"
    else:
        score = "high"
        rec = "proceed"

    df = df.reset_index(drop=True)
    return df, DataQualityReport(
        market=market, field="price", quality_score=score, issues=issues,
        recommendation=rec, coverage_pct=coverage_pct,
        rows_total=rows_total, rows_valid=rows_valid,
    )


def clean_load(df: pd.DataFrame, market: str) -> Tuple[pd.DataFrame, DataQualityReport]:
    if df.empty:
        return df, DataQualityReport(
            market=market, field="load", quality_score="low",
            issues=[{"type": "empty"}], recommendation="halt_and_investigate",
        )
    df = normalize_timestamps(df, "timestamp_utc")
    df = df.sort_values("timestamp_utc").drop_duplicates(subset=["timestamp_utc"])
    issues: List[Dict] = []
    rows_total = len(df)
    rows_valid = rows_total
    nan_mask = df["load_mw"].isna()
    if nan_mask.any():
        issues.append({"type": "nan", "count": int(nan_mask.sum())})
        rows_valid -= int(nan_mask.sum())
        df = df[~nan_mask]
    score = "high" if rows_valid / max(rows_total, 1) > 0.95 else "medium"
    return df.reset_index(drop=True), DataQualityReport(
        market=market, field="load", quality_score=score, issues=issues,
        recommendation="proceed" if score == "high" else "proceed_with_caveats",
        rows_total=rows_total, rows_valid=rows_valid,
    )


def clean_generation(df: pd.DataFrame, market: str) -> Tuple[pd.DataFrame, DataQualityReport]:
    if df.empty:
        return df, DataQualityReport(
            market=market, field="generation", quality_score="low",
            issues=[{"type": "empty"}], recommendation="halt_and_investigate",
        )
    df = normalize_timestamps(df, "timestamp_utc")
    df = df.sort_values(["timestamp_utc", "technology"]).drop_duplicates(["timestamp_utc", "technology"])
    issues: List[Dict] = []
    rows_total = len(df)
    rows_valid = rows_total
    nan_mask = df["generation_mw"].isna()
    if nan_mask.any():
        issues.append({"type": "nan", "count": int(nan_mask.sum())})
        rows_valid -= int(nan_mask.sum())
        df = df[~nan_mask]
    df["generation_mw"] = df["generation_mw"].clip(lower=0)
    score = "high" if rows_valid / max(rows_total, 1) > 0.95 else "medium"
    return df.reset_index(drop=True), DataQualityReport(
        market=market, field="generation", quality_score=score, issues=issues,
        recommendation="proceed" if score == "high" else "proceed_with_caveats",
        rows_total=rows_total, rows_valid=rows_valid,
    )
