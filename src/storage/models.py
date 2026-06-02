"""Standardized data models used across the pipeline."""
from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, field_validator


class PriceObservation(BaseModel):
    """Hourly day-ahead price observation."""
    market: str
    timestamp_utc: datetime
    price_eur_per_mwh: float
    source: str = "UNKNOWN"

    @field_validator("market")
    @classmethod
    def market_must_be_valid(cls, v: str) -> str:
        valid = {"DE", "AT", "BE", "ES", "UK"}
        if v not in valid:
            raise ValueError(f"market must be one of {valid}, got {v!r}")
        return v


class LoadObservation(BaseModel):
    market: str
    timestamp_utc: datetime
    load_mw: float
    source: str = "UNKNOWN"


class GenerationObservation(BaseModel):
    market: str
    technology: str  # solar, wind_onshore, wind_offshore
    timestamp_utc: datetime
    generation_mw: float
    is_forecast: bool = False
    source: str = "UNKNOWN"


class NewsArticle(BaseModel):
    headline: str
    source: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
    summary: Optional[str] = None
    raw_text: Optional[str] = None
    markets: List[str] = Field(default_factory=list)
    relevance: Optional[Literal["high", "medium", "low"]] = None
    event_type: Optional[str] = None
    linked_signals: List[str] = Field(default_factory=list)


class MarketSignal(BaseModel):
    id: str
    signal_date: str  # ISO date
    signal_type: Literal[
        "spike",
        "negative_price",
        "volatility_shift",
        "correlation_break",
        "renewable_surge",
        "demand_drop",
    ]
    market: str
    timestamp_utc: Optional[datetime] = None
    value: Optional[float] = None
    severity: Literal["informational", "notable", "significant", "critical"] = "notable"
    statistical_context: Optional[str] = None
    description: str
    confidence: Literal["high", "medium", "low"] = "medium"
    z_score: Optional[float] = None


class CommercialImplication(BaseModel):
    signal_id: str
    bess_opportunity: str
    flexibility_relevance: str
    trading_implication: str
    risk_flag: str
    revenue_estimate: str
    confidence: Literal["high", "medium", "low"] = "medium"
    structural_vs_transient: Literal["structural", "transient", "unclear"] = "transient"


class MarketNote(BaseModel):
    note_date: str
    note_type: Literal["daily", "weekly", "alert_spike", "alert_negative", "linkedin"]
    markets: List[str]
    content: str
    linked_signals: List[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"
    data_limitations: str = ""
    status: Literal["draft", "in_review", "approved", "rejected", "published"] = "draft"
