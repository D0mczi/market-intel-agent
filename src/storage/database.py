"""SQLAlchemy database models and persistence layer."""
from __future__ import annotations

import logging
from pathlib import Path
from datetime import datetime, date as date_cls
from typing import List, Optional
from urllib.parse import urlparse

from sqlalchemy import (
    Column, DateTime, Date, Integer, String, Text, Boolean, Float,
    ForeignKey, JSON, create_engine, Index,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

from config.settings import settings

logger = logging.getLogger(__name__)

Base = declarative_base()


class PriceRow(Base):
    __tablename__ = "day_ahead_prices"
    id = Column(Integer, primary_key=True)
    market = Column(String(5), nullable=False, index=True)
    timestamp_utc = Column(DateTime(timezone=True), nullable=False, index=True)
    price_eur_per_mwh = Column(Float, nullable=False)
    source = Column(String(50), default="UNKNOWN")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    __table_args__ = (
        Index("ix_price_market_ts", "market", "timestamp_utc", unique=True),
    )


class LoadRow(Base):
    __tablename__ = "load_data"
    id = Column(Integer, primary_key=True)
    market = Column(String(5), nullable=False, index=True)
    timestamp_utc = Column(DateTime(timezone=True), nullable=False, index=True)
    load_mw = Column(Float, nullable=False)
    source = Column(String(50), default="UNKNOWN")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class GenerationRow(Base):
    __tablename__ = "renewable_generation"
    id = Column(Integer, primary_key=True)
    market = Column(String(5), nullable=False, index=True)
    technology = Column(String(30), nullable=False, index=True)
    timestamp_utc = Column(DateTime(timezone=True), nullable=False, index=True)
    generation_mw = Column(Float, nullable=False)
    is_forecast = Column(Boolean, default=False)
    source = Column(String(50), default="UNKNOWN")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class SignalRow(Base):
    __tablename__ = "signals"
    id = Column(String(50), primary_key=True)
    signal_date = Column(Date, nullable=False, index=True)
    signal_type = Column(String(30), nullable=False, index=True)
    market = Column(String(5), nullable=False, index=True)
    timestamp_utc = Column(DateTime(timezone=True))
    value = Column(Float)
    severity = Column(String(15))
    statistical_context = Column(Text)
    description = Column(Text)
    confidence = Column(String(10))
    z_score = Column(Float)
    extra = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class NewsRow(Base):
    __tablename__ = "news_events"
    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False, index=True)
    headline = Column(Text, nullable=False)
    source = Column(String(200))
    url = Column(Text)
    published_at = Column(DateTime(timezone=True))
    summary = Column(Text)
    raw_text = Column(Text)
    markets = Column(JSON)
    relevance = Column(String(10))
    event_type = Column(String(30))
    extra = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class ImplicationRow(Base):
    __tablename__ = "implications"
    id = Column(Integer, primary_key=True)
    signal_id = Column(String(50), ForeignKey("signals.id"), index=True)
    date = Column(Date, nullable=False, index=True)
    bess_opportunity = Column(Text)
    flexibility_relevance = Column(Text)
    trading_implication = Column(Text)
    risk_flag = Column(Text)
    revenue_estimate = Column(Text)
    confidence = Column(String(10))
    structural_vs_transient = Column(String(15))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class NoteRow(Base):
    __tablename__ = "market_notes"
    id = Column(Integer, primary_key=True)
    note_date = Column(Date, nullable=False, index=True)
    note_type = Column(String(20), nullable=False, index=True)
    markets = Column(JSON)
    content = Column(Text, nullable=False)
    linked_signals = Column(JSON)
    confidence = Column(String(10))
    data_limitations = Column(Text)
    status = Column(String(20), default="draft", index=True)
    reviewed_by = Column(String(100))
    reviewed_at = Column(DateTime(timezone=True))
    published_at = Column(DateTime(timezone=True))
    reviewer_notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    __table_args__ = (
        Index("ix_note_date_type", "note_date", "note_type"),
    )


class QualityLogRow(Base):
    __tablename__ = "data_quality_log"
    id = Column(Integer, primary_key=True)
    check_date = Column(Date, nullable=False, index=True)
    market = Column(String(5), index=True)
    quality_score = Column(String(10))
    issues = Column(JSON)
    recommendation = Column(String(30))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


# ── Engine + session factory ──
_engine = None
_SessionLocal: Optional[sessionmaker] = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        _ensure_database_parent(settings.database_url)
        _engine = create_engine(
            settings.database_url,
            echo=False,
            future=True,
        )
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def _ensure_database_parent(database_url: str) -> None:
    """Create the parent folder for local SQLite databases."""
    parsed = urlparse(database_url)
    if parsed.scheme != "sqlite":
        return

    db_path = parsed.path
    if database_url.startswith("sqlite:///") and not database_url.startswith("sqlite:////"):
        db_path = database_url.removeprefix("sqlite:///")
    if not db_path or db_path == ":memory:":
        return

    Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    """Create all tables."""
    engine = get_engine()
    Base.metadata.create_all(engine)
    logger.debug("Database initialized at %s", settings.database_url)


def get_session() -> Session:
    if _SessionLocal is None:
        get_engine()
    return _SessionLocal()


# ── Persistence helpers ──
def _to_date(value) -> date_cls:
    """Convert a string or date-like value to a date object."""
    if value is None:
        return datetime.utcnow().date()
    if isinstance(value, date_cls):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            return datetime.utcnow().date()
    return datetime.utcnow().date()


def save_prices(session: Session, df) -> int:
    from src.storage.models import PriceObservation
    n = 0
    for _, row in df.iterrows():
        obs = PriceObservation(
            market=row["market"],
            timestamp_utc=row["timestamp_utc"],
            price_eur_per_mwh=float(row["price_eur_per_mwh"]),
            source=row.get("source", "UNKNOWN"),
        )
        existing = session.query(PriceRow).filter_by(
            market=obs.market, timestamp_utc=obs.timestamp_utc
        ).first()
        if existing:
            existing.price_eur_per_mwh = obs.price_eur_per_mwh
            existing.source = obs.source
        else:
            session.add(PriceRow(
                market=obs.market,
                timestamp_utc=obs.timestamp_utc,
                price_eur_per_mwh=obs.price_eur_per_mwh,
                source=obs.source,
            ))
            n += 1
    session.commit()
    return n


def save_signals(session: Session, signals) -> int:
    from src.storage.models import MarketSignal
    n = 0
    for s in signals:
        if isinstance(s, MarketSignal):
            existing = session.query(SignalRow).filter_by(id=s.id).first()
            if existing:
                existing.severity = s.severity
                existing.confidence = s.confidence
                existing.description = s.description
            else:
                session.add(SignalRow(
                    id=s.id,
                    signal_date=_to_date(s.signal_date),
                    signal_type=s.signal_type,
                    market=s.market,
                    timestamp_utc=s.timestamp_utc,
                    value=s.value,
                    severity=s.severity,
                    statistical_context=s.statistical_context,
                    description=s.description,
                    confidence=s.confidence,
                    z_score=s.z_score,
                ))
                n += 1
    session.commit()
    return n


def save_news(session: Session, articles) -> int:
    from src.storage.models import NewsArticle
    n = 0
    for a in articles:
        if isinstance(a, NewsArticle):
            session.add(NewsRow(
                date=a.published_at.date() if a.published_at else datetime.utcnow().date(),
                headline=a.headline,
                source=a.source,
                url=a.url,
                published_at=a.published_at,
                summary=a.summary,
                raw_text=a.raw_text,
                markets=a.markets,
                relevance=a.relevance,
                event_type=a.event_type,
            ))
            n += 1
    session.commit()
    return n


def save_implications(session: Session, implications) -> int:
    from src.storage.models import CommercialImplication
    n = 0
    for imp in implications:
        if isinstance(imp, CommercialImplication):
            imp_date = datetime.utcnow().date()
            session.add(ImplicationRow(
                signal_id=imp.signal_id,
                date=imp_date,
                bess_opportunity=imp.bess_opportunity,
                flexibility_relevance=imp.flexibility_relevance,
                trading_implication=imp.trading_implication,
                risk_flag=imp.risk_flag,
                revenue_estimate=imp.revenue_estimate,
                confidence=imp.confidence,
                structural_vs_transient=imp.structural_vs_transient,
            ))
            n += 1
    session.commit()
    return n


def save_note(session: Session, note) -> int:
    from src.storage.models import MarketNote
    if not isinstance(note, MarketNote):
        return 0
    row = NoteRow(
        note_date=_to_date(note.note_date),
        note_type=note.note_type,
        markets=note.markets,
        content=note.content,
        linked_signals=note.linked_signals,
        confidence=note.confidence,
        data_limitations=note.data_limitations,
        status=note.status,
    )
    session.add(row)
    session.commit()
    return row.id


def get_draft_notes(session: Session, note_type: Optional[str] = None) -> List[NoteRow]:
    q = session.query(NoteRow).filter(NoteRow.status == "draft")
    if note_type:
        q = q.filter(NoteRow.note_type == note_type)
    return q.order_by(NoteRow.created_at.desc()).all()


def update_note_status(
    session: Session,
    note_id: int,
    status: str,
    reviewer: str,
    notes: str = "",
    content: Optional[str] = None,
) -> None:
    row = session.query(NoteRow).filter_by(id=note_id).first()
    if not row:
        return
    if content is not None:
        row.content = content
    row.status = status
    row.reviewed_by = reviewer
    row.reviewed_at = datetime.utcnow()
    row.reviewer_notes = notes
    if status == "published":
        row.published_at = datetime.utcnow()
    session.commit()
