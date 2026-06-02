"""Test the note generation layer."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.notes.daily import generate_daily_note, _render_template  # noqa: E402
from src.notes.weekly import generate_weekly_note  # noqa: E402
from src.notes.alerts import generate_spike_alert, generate_negative_price_alert  # noqa: E402
from src.notes.linkedin import generate_linkedin_post  # noqa: E402
from src.storage.models import MarketSignal, CommercialImplication, NewsArticle, MarketNote  # noqa: E402


def make_prices(market: str, n: int = 24 * 35, base: float = 50.0, vol: float = 10.0):
    rng = np.random.default_rng(1)
    hours = pd.date_range(end=datetime.utcnow().replace(minute=0, second=0, microsecond=0), periods=n, freq="h", tz="UTC")
    return pd.DataFrame({
        "timestamp_utc": hours,
        "market": market,
        "price_eur_per_mwh": base + rng.normal(0, vol, n),
        "source": "TEST",
    })


def test_render_template_produces_note():
    target = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    prices = {m: make_prices(m) for m in ["DE", "AT", "BE", "ES", "UK"]}
    sigs = [MarketSignal(
        id="NEG-001", signal_date=target, signal_type="negative_price",
        market="DE", value=-30.0, severity="notable",
        description="Negative price in DE", confidence="high",
    )]
    impls = [CommercialImplication(
        signal_id="NEG-001", bess_opportunity="Charge", flexibility_relevance="DR trigger",
        trading_implication="Long overnight", risk_flag="none",
        revenue_estimate="~150 EUR/MW", confidence="medium", structural_vs_transient="transient"
    )]
    text = _render_template(target, ["DE", "AT", "BE", "ES", "UK"], prices, sigs, impls, [])
    assert "enspired — DAILY MARKET INTELLIGENCE NOTE" in text
    assert "DE" in text
    assert "NEGATIVE PRICE EVENTS" in text
    assert "BESS / FLEXIBILITY RELEVANCE" in text
    assert "validated against 2 independent sources" not in text
    assert "synthetic fallback data" in text


def test_generate_daily_note_returns_model():
    target = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    prices = {m: make_prices(m) for m in ["DE", "AT", "BE", "ES", "UK"]}
    note = generate_daily_note(target, ["DE", "AT", "BE", "ES", "UK"], prices, [], [], [], use_llm=False)
    assert isinstance(note, MarketNote)
    assert note.note_type == "daily"
    assert note.status == "draft"
    assert len(note.content) > 100


def test_generate_weekly_note_returns_model():
    end = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    start = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
    prices = {m: make_prices(m) for m in ["DE", "AT", "BE", "ES", "UK"]}
    note = generate_weekly_note(start, end, ["DE", "AT", "BE", "ES", "UK"], prices, [], [], [], use_llm=False)
    assert note.note_type == "weekly"
    assert "WEEKLY EXECUTIVE SUMMARY" in note.content


def test_spike_alert_format():
    sig = MarketSignal(
        id="S1", signal_date="2025-01-01", signal_type="spike", market="DE",
        value=300.0, severity="critical", description="Big spike",
        statistical_context="z=3.1", confidence="high", z_score=3.1,
    )
    alert = generate_spike_alert(sig)
    assert "PRICE SPIKE ALERT" in alert.content
    assert "DE" in alert.content


def test_linkedin_post_returns_model():
    target = "2025-01-01"
    prices = {m: make_prices(m) for m in ["DE"]}
    note = generate_daily_note(target, ["DE"], prices, [], [], [], use_llm=False)
    li = generate_linkedin_post(note, [])
    assert li.note_type == "linkedin"
    assert len(li.content) > 0
