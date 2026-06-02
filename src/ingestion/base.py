"""Base interface for data ingestion."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from typing import List, Optional

import pandas as pd

from src.storage.models import PriceObservation, LoadObservation, GenerationObservation, NewsArticle


class BaseIngestor(ABC):
    """Common interface for all data ingestors."""

    source_name: str = "BASE"

    @abstractmethod
    def fetch_day_ahead_prices(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        """Return DataFrame with columns: timestamp_utc, market, price_eur_per_mwh, source."""
        ...

    @abstractmethod
    def fetch_load(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        """Return DataFrame with columns: timestamp_utc, market, load_mw, source."""
        ...

    @abstractmethod
    def fetch_generation(
        self, market: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        """Return DataFrame with columns: timestamp_utc, market, technology, generation_mw, is_forecast, source."""
        ...


class BaseNewsIngestor(ABC):
    """Common interface for news ingestors."""

    source_name: str = "NEWS_BASE"

    @abstractmethod
    def fetch_news(
        self, markets: List[str], start: date, end: date
    ) -> List[NewsArticle]:
        ...


def hourly_range(start: datetime, end: datetime) -> pd.DatetimeIndex:
    """Return hourly UTC index covering [start, end)."""
    return pd.date_range(start=start, end=end, freq="h", tz="UTC")
