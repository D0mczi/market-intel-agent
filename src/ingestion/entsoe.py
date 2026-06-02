"""ENTSO-E Transparency Platform ingestor.

Uses the entsoe-py library. Requires a valid ENTSO-E API key in env.
Falls back gracefully if the key is not set or the call fails.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from config.markets import MARKETS, MarketConfig, convert_to_eur
from config.settings import settings
from src.ingestion.base import BaseIngestor, BaseNewsIngestor

logger = logging.getLogger(__name__)


class ENTSOEIngestor(BaseIngestor):
    """Pulls day-ahead prices, load, and generation from ENTSO-E."""

    source_name = "ENTSOE"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.entsoe_api_key
        self._client = None
        if self.api_key and self.api_key != "your_entsoe_transparency_api_key_here":
            try:
                from entsoe import EntsoePandasClient
                self._client = EntsoePandasClient(api_key=self.api_key)
                logger.info("ENTSO-E client initialized.")
            except Exception as e:
                logger.warning("Failed to initialize ENTSO-E client: %s", e)
                self._client = None
        else:
            logger.info("No ENTSO-E API key — will use fallback data sources.")

    @property
    def available(self) -> bool:
        return self._client is not None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=20))
    def fetch_day_ahead_prices(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        if not self.available:
            raise RuntimeError("ENTSO-E client not available (no API key)")

        cfg: MarketConfig = MARKETS[market]
        start_ts = pd.Timestamp(start).tz_localize("UTC")
        end_ts = pd.Timestamp(end).tz_localize("UTC")

        series = self._client.query_day_ahead_prices(
            country_code=cfg.entsoe_area, start=start_ts, end=end_ts
        )
        df = series.reset_index()
        df.columns = ["timestamp_utc", "price_eur_per_mwh"]
        df["market"] = market
        df["source"] = self.source_name
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        # If GBP (UK), convert to EUR
        if cfg.currency == "GBP":
            df["price_eur_per_mwh"] = df["price_eur_per_mwh"].apply(
                lambda v: convert_to_eur(v, "GBP")
            )
        return df[["timestamp_utc", "market", "price_eur_per_mwh", "source"]]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=20))
    def fetch_load(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        if not self.available:
            raise RuntimeError("ENTSO-E client not available")
        cfg = MARKETS[market]
        start_ts = pd.Timestamp(start).tz_localize("UTC")
        end_ts = pd.Timestamp(end).tz_localize("UTC")
        try:
            series = self._client.query_load(
                country_code=cfg.entsoe_area, start=start_ts, end=end_ts
            )
        except Exception as e:
            logger.warning("ENTSO-E load query failed for %s: %s", market, e)
            return pd.DataFrame(columns=["timestamp_utc", "market", "load_mw", "source"])
        df = series.reset_index()
        df.columns = ["timestamp_utc", "load_mw"]
        df["market"] = market
        df["source"] = self.source_name
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        return df[["timestamp_utc", "market", "load_mw", "source"]]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=20))
    def fetch_generation(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        if not self.available:
            raise RuntimeError("ENTSO-E client not available")
        cfg = MARKETS[market]
        start_ts = pd.Timestamp(start).tz_localize("UTC")
        end_ts = pd.Timestamp(end).tz_localize("UTC")
        rows = []
        try:
            gen_df = self._client.query_generation(
                country_code=cfg.entsoe_area, start=start_ts, end=end_ts
            )
            if isinstance(gen_df, pd.DataFrame):
                for col in gen_df.columns:
                    tech = str(col).lower()
                    sub = gen_df[col].reset_index()
                    sub.columns = ["timestamp_utc", "generation_mw"]
                    sub["technology"] = tech
                    rows.append(sub)
        except Exception as e:
            logger.warning("ENTSO-E generation query failed for %s: %s", market, e)
        if not rows:
            return pd.DataFrame(
                columns=["timestamp_utc", "market", "technology", "generation_mw", "is_forecast", "source"]
            )
        out = pd.concat(rows, ignore_index=True)
        out["market"] = market
        out["is_forecast"] = False
        out["source"] = self.source_name
        out["timestamp_utc"] = pd.to_datetime(out["timestamp_utc"], utc=True)
        return out[
            ["timestamp_utc", "market", "technology", "generation_mw", "is_forecast", "source"]
        ]
