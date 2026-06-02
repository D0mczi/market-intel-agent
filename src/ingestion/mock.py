"""Synthetic data generator for offline testing and demos.

Generates realistic day-ahead price curves with:
- Diurnal load pattern
- Solar/wind generation shaping
- Occasional negative price windows
- Occasional price spikes
- Cross-market correlation

Seeded with a market-specific base price and volatility profile.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd

from config.markets import MARKETS
from src.ingestion.base import BaseIngestor, BaseNewsIngestor
from src.storage.models import NewsArticle

logger = logging.getLogger(__name__)


MARKET_PROFILES = {
    "DE": {
        "base": 75.0, "vol": 28.0, "peak_mult": 1.6, "neg_freq": 0.06, "spike_freq": 0.02,
        "renewable_share": 0.55, "load_base": 55000, "solar_peak": 45000, "wind_avg": 18000,
    },
    "AT": {
        "base": 70.0, "vol": 24.0, "peak_mult": 1.5, "neg_freq": 0.04, "spike_freq": 0.02,
        "renewable_share": 0.78, "load_base": 8500, "solar_peak": 4500, "wind_avg": 2200,
    },
    "BE": {
        "base": 78.0, "vol": 26.0, "peak_mult": 1.55, "neg_freq": 0.03, "spike_freq": 0.02,
        "renewable_share": 0.30, "load_base": 10500, "solar_peak": 5500, "wind_avg": 2500,
    },
    "ES": {
        "base": 65.0, "vol": 32.0, "peak_mult": 1.8, "neg_freq": 0.02, "spike_freq": 0.05,
        "renewable_share": 0.50, "load_base": 28000, "solar_peak": 22000, "wind_avg": 12000,
    },
    "UK": {
        "base": 95.0, "vol": 35.0, "peak_mult": 1.7, "neg_freq": 0.01, "spike_freq": 0.04,
        "renewable_share": 0.42, "load_base": 35000, "solar_peak": 12000, "wind_avg": 14000,
    },
}


class MockIngestor(BaseIngestor):
    """Generates synthetic but realistic market data for offline development."""

    source_name = "MOCK"

    def __init__(self, seed: int = 42):
        self.rng = np.random.default_rng(seed)

    def _hour_of_day_profile(self, n: int) -> np.ndarray:
        """Returns 0-1 weights for diurnal demand curve (peak 8-10 and 18-21)."""
        hours = np.arange(n) % 24
        morning = 1.4 * np.exp(-0.5 * ((hours - 9) / 2.5) ** 2)
        evening = 1.6 * np.exp(-0.5 * ((hours - 19) / 2.5) ** 2)
        base = 0.7 + 0.05 * np.sin(2 * np.pi * hours / 24)
        return base + morning + evening

    def _solar_profile(self, n: int) -> np.ndarray:
        """Returns MW-shaped solar curve for 24h periods."""
        hours = np.arange(n) % 24
        solar = np.maximum(0, np.sin(np.pi * (hours - 6) / 12))
        return solar

    def _wind_profile(self, n: int) -> np.ndarray:
        """Smooth random walk representing wind variability."""
        return 0.5 + 0.4 * np.sin(np.linspace(0, 4 * np.pi, n)) + self.rng.normal(0, 0.15, n).cumsum() * 0.05

    def fetch_day_ahead_prices(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        profile = MARKET_PROFILES[market]
        hours = pd.date_range(start=start, end=end - timedelta(hours=1), freq="h", tz="UTC")
        n = len(hours)
        diurnal = self._hour_of_day_profile(n)
        solar = self._solar_profile(n)
        wind = np.clip(self._wind_profile(n), 0.05, 1.0)

        renewable_pressure = -profile["base"] * 0.35 * solar - profile["base"] * 0.20 * wind
        baseline = profile["base"] * diurnal * 0.6 + renewable_pressure
        noise = self.rng.normal(0, profile["vol"] * 0.4, n)
        prices = baseline + noise
        # Inject negative prices
        neg_mask = (solar > 0.85) & (diurnal < 0.9) & (self.rng.random(n) < profile["neg_freq"])
        prices[neg_mask] -= self.rng.uniform(20, 90, neg_mask.sum())
        # Inject spikes
        spike_mask = self.rng.random(n) < profile["spike_freq"]
        prices[spike_mask] += self.rng.uniform(80, 200, spike_mask.sum())
        # Cross-market noise
        prices += self.rng.normal(0, 2.0, n)

        df = pd.DataFrame({
            "timestamp_utc": hours,
            "market": market,
            "price_eur_per_mwh": np.round(prices, 2),
            "source": self.source_name,
        })
        return df

    def fetch_load(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        profile = MARKET_PROFILES[market]
        hours = pd.date_range(start=start, end=end - timedelta(hours=1), freq="h", tz="UTC")
        n = len(hours)
        diurnal = self._hour_of_day_profile(n)
        weekday = pd.DatetimeIndex(hours).dayofweek
        weekend_dip = np.where(weekday >= 5, 0.85, 1.0)
        load = profile["load_base"] * diurnal * weekend_dip + self.rng.normal(0, profile["load_base"] * 0.02, n)
        return pd.DataFrame({
            "timestamp_utc": hours,
            "market": market,
            "load_mw": np.round(load, 1),
            "source": self.source_name,
        })

    def fetch_generation(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        profile = MARKET_PROFILES[market]
        hours = pd.date_range(start=start, end=end - timedelta(hours=1), freq="h", tz="UTC")
        n = len(hours)
        solar_shape = self._solar_profile(n)
        wind_shape = np.clip(self._wind_profile(n), 0.05, 1.0)
        solar = profile["solar_peak"] * solar_shape * (0.85 + 0.3 * self.rng.random(n))
        wind = profile["wind_avg"] * wind_shape * (0.9 + 0.2 * self.rng.random(n))
        df_solar = pd.DataFrame({
            "timestamp_utc": hours, "market": market,
            "technology": "solar", "generation_mw": np.round(solar, 1),
            "is_forecast": False, "source": self.source_name,
        })
        df_wind = pd.DataFrame({
            "timestamp_utc": hours, "market": market,
            "technology": "wind", "generation_mw": np.round(wind, 1),
            "is_forecast": False, "source": self.source_name,
        })
        return pd.concat([df_solar, df_wind], ignore_index=True)


class MockNewsIngestor(BaseNewsIngestor):
    """Generates synthetic news articles for offline development."""

    source_name = "MOCK_NEWS"

    SAMPLE_HEADLINES = [
        ("German solar output hits seasonal high, midday prices turn negative", "DE", "renewable_surge", "high"),
        ("Spain activates CCGT capacity as wind generation drops below 4 GW", "ES", "supply_disruption", "high"),
        ("UK gas price lift sustains UK-DE spread above 25 EUR/MWh", "UK", "market_design", "medium"),
        ("Belgian grid operator flags tight evening margins on Monday", "BE", "infrastructure", "medium"),
        ("Austrian regulator publishes new market design consultation on flexibility", "AT", "regulatory", "high"),
        ("BESS revenue tracker: 2h battery captures 320 EUR/MW in DE negative-price window", "DE", "infrastructure", "medium"),
        ("European Commission proposes updated electricity market design", "EU", "regulatory", "high"),
        ("Negative prices in Germany reach 18 hours this week", "DE", "market_design", "high"),
    ]

    def fetch_news(
        self, markets: List[str], start, end
    ) -> List[NewsArticle]:
        rng = np.random.default_rng(int(str(start).replace("-", "")) % 10000)
        chosen = rng.choice(len(self.SAMPLE_HEADLINES), size=min(6, len(self.SAMPLE_HEADLINES)), replace=False)
        articles = []
        for idx in chosen:
            headline, market, event_type, relevance = self.SAMPLE_HEADLINES[idx]
            if market not in markets and market != "EU":
                continue
            articles.append(NewsArticle(
                headline=headline,
                source="EnergyMockNews",
                url=f"https://example.com/article/{idx}",
                published_at=start,
                summary=headline + ".",
                markets=[market] if market != "EU" else markets,
                relevance=relevance,
                event_type=event_type,
            ))
        return articles
