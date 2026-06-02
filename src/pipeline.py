"""Pipeline orchestrator: ingestion → cleaning → detection → classification →
implications → note generation → review → distribution."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd
from rich.console import Console
from rich.table import Table
from rich import print as rprint

from config.markets import MARKETS
from config.settings import settings
from src.cleaning import clean_prices, clean_load, clean_generation
from src.detection import detect_all, deduplicate_signals
from src.classification import rank_signals, enrich_signals_with_llm
from src.implications import generate_implications
from src.notes import (
    generate_daily_note,
    generate_weekly_note,
    generate_alerts_for_signals,
    generate_linkedin_post,
)
from src.ingestion.mock import MockIngestor, MockNewsIngestor
from src.ingestion.entsoe import ENTSOEIngestor
from src.ingestion.news import RSSNewsIngestor
from src.storage import database as db

logger = logging.getLogger(__name__)
console = Console()


@dataclass
class PipelineResult:
    target_date: str
    markets: List[str]
    n_signals: int = 0
    n_implications: int = 0
    n_alerts: int = 0
    note_id: Optional[int] = None
    weekly_note_id: Optional[int] = None
    linkedin_note_id: Optional[int] = None
    note_content: str = ""
    weekly_content: str = ""
    linkedin_content: str = ""
    alerts: List[Dict] = field(default_factory=list)
    signals: List = field(default_factory=list)
    implications: List = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class MarketIntelPipeline:
    """End-to-end pipeline orchestrator."""

    def __init__(self, use_llm: Optional[bool] = None, use_real_data: Optional[bool] = None):
        self.use_llm = use_llm if use_llm is not None else settings.use_llm
        self.use_real_data = use_real_data if use_real_data is not None else settings.use_real_data
        self._setup_ingestors()

    def _setup_ingestors(self):
        # Price/load/generation ingestor: prefer real ENTSO-E, fallback to mock
        self.entsoe = ENTSOEIngestor()
        self.mock = MockIngestor()
        self.use_entsoe = self.entsoe.available and self.use_real_data

        # News ingestor: prefer real RSS, fallback to mock
        self.rss = RSSNewsIngestor()
        self.mock_news = MockNewsIngestor()

    def _fetch_prices(self, market: str, start: datetime, end: datetime) -> pd.DataFrame:
        if self.use_entsoe:
            try:
                return self.entsoe.fetch_day_ahead_prices(market, start, end)
            except Exception as e:
                logger.warning("ENTSO-E prices failed for %s: %s — using mock", market, e)
        return self.mock.fetch_day_ahead_prices(market, start, end)

    def _fetch_load(self, market: str, start: datetime, end: datetime) -> pd.DataFrame:
        if self.use_entsoe:
            try:
                return self.entsoe.fetch_load(market, start, end)
            except Exception as e:
                logger.warning("ENTSO-E load failed for %s: %s — using mock", market, e)
        return self.mock.fetch_load(market, start, end)

    def _fetch_generation(self, market: str, start: datetime, end: datetime) -> pd.DataFrame:
        if self.use_entsoe:
            try:
                return self.entsoe.fetch_generation(market, start, end)
            except Exception as e:
                logger.warning("ENTSO-E generation failed for %s: %s — using mock", market, e)
        return self.mock.fetch_generation(market, start, end)

    def _fetch_news(self, markets: List[str], start, end) -> List:
        try:
            articles = self.rss.fetch_news(markets, start, end)
            if not articles:
                logger.info("No real news — using mock.")
                return self.mock_news.fetch_news(markets, start, end)
            return articles
        except Exception as e:
            logger.warning("RSS news failed: %s — using mock", e)
            return self.mock_news.fetch_news(markets, start, end)

    def run_daily(self, target_date: str, markets: Optional[List[str]] = None) -> PipelineResult:
        """Run the daily pipeline for the given date."""
        markets = markets or settings.default_markets
        result = PipelineResult(target_date=target_date, markets=markets)

        # Date range: 30 days back for rolling stats, through end of target_date
        target_dt = datetime.fromisoformat(target_date)
        start = target_dt - timedelta(days=30)
        end = target_dt + timedelta(days=1)

        # 1. Ingestion
        console.rule(f"[bold blue]1. Ingestion for {target_date}")
        prices: Dict[str, pd.DataFrame] = {}
        load: Dict[str, pd.DataFrame] = {}
        generation: Dict[str, pd.DataFrame] = {}

        for market in markets:
            try:
                prices[market] = self._fetch_prices(market, start, end)
                load[market] = self._fetch_load(market, start, end)
                generation[market] = self._fetch_generation(market, start, end)
                rprint(f"  [green]✓[/green] {market}: {len(prices[market])} price obs")
            except Exception as e:
                result.errors.append(f"Ingestion {market}: {e}")
                rprint(f"  [red]✗[/red] {market}: {e}")

        # 2. Cleaning
        console.rule("[bold blue]2. Cleaning")
        clean_prices_data: Dict[str, pd.DataFrame] = {}
        clean_load_data: Dict[str, pd.DataFrame] = {}
        clean_gen_data: Dict[str, pd.DataFrame] = {}
        for market in markets:
            try:
                pdf, _ = clean_prices(prices[market], market)
                clean_prices_data[market] = pdf
                ldf, _ = clean_load(load[market], market)
                clean_load_data[market] = ldf
                gdf, _ = clean_generation(generation[market], market)
                clean_gen_data[market] = gdf
            except Exception as e:
                result.errors.append(f"Cleaning {market}: {e}")

        # 3. Anomaly detection
        console.rule("[bold blue]3. Anomaly Detection")
        signals = detect_all(clean_prices_data, clean_load_data, clean_gen_data)
        signals = deduplicate_signals(signals)
        result.signals = signals
        result.n_signals = len(signals)
        rprint(f"  [cyan]→[/cyan] {len(signals)} signals detected")

        # 4. News
        console.rule("[bold blue]4. News Extraction")
        news = self._fetch_news(markets, target_dt.date(), target_dt.date())
        rprint(f"  [cyan]→[/cyan] {len(news)} news articles")

        # 5. Classification (LLM enrichment)
        if self.use_llm and signals:
            console.rule("[bold blue]5. LLM Signal Enrichment")
            signals = enrich_signals_with_llm(signals, target_date, markets)

        # 6. Commercial implications
        console.rule("[bold blue]6. Commercial Implications")
        implications = generate_implications(
            signals=signals, news=news, date=target_date,
            use_llm=self.use_llm,
        )
        result.implications = implications
        result.n_implications = len(implications)
        rprint(f"  [cyan]→[/cyan] {len(implications)} implications generated")

        # 7. Note generation
        console.rule("[bold blue]7. Note Generation")
        daily_note = generate_daily_note(
            target_date, markets, clean_prices_data, signals, implications, news,
            use_llm=self.use_llm,
        )
        result.note_content = daily_note.content

        # 8. Weekly + LinkedIn (best-effort)
        week_start = (target_dt - timedelta(days=6)).date().isoformat()
        week_end = target_date
        try:
            weekly_note = generate_weekly_note(
                week_start, week_end, markets,
                clean_prices_data, signals, implications, news,
                use_llm=self.use_llm,
            )
            result.weekly_content = weekly_note.content
            result.weekly_note_id = self._persist(weekly_note)
        except Exception as e:
            result.errors.append(f"Weekly note: {e}")

        try:
            linkedin_note = generate_linkedin_post(daily_note, news)
            result.linkedin_content = linkedin_note.content
            result.linkedin_note_id = self._persist(linkedin_note)
        except Exception as e:
            result.errors.append(f"LinkedIn post: {e}")

        # 9. Alerts
        console.rule("[bold blue]8. Alert Generation")
        alerts = generate_alerts_for_signals(signals)
        result.alerts = [
            {"type": a.note_type, "market": a.markets[0] if a.markets else "", "content": a.content}
            for a in alerts
        ]
        result.n_alerts = len(alerts)
        for a in alerts:
            self._persist(a)

        # 10. Persist
        console.rule("[bold blue]9. Persist")
        try:
            db.init_db()
            with db.get_session() as s:
                db.save_signals(s, signals)
                db.save_news(s, news)
                db.save_implications(s, implications)
                result.note_id = db.save_note(s, daily_note)
        except Exception as e:
            result.errors.append(f"Persistence: {e}")
        rprint(f"  [green]✓[/green] Note persisted (id={result.note_id})")

        # 11. Summary
        console.rule("[bold green]Pipeline Complete")
        self._print_summary(result)
        return result

    def _persist(self, note) -> int:
        try:
            db.init_db()
            with db.get_session() as s:
                return db.save_note(s, note)
        except Exception as e:
            logger.error("Persist failed: %s", e)
            return 0

    def _print_summary(self, result: PipelineResult):
        table = Table(title="Pipeline Summary", show_header=True, header_style="bold")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Date", result.target_date)
        table.add_row("Markets", ", ".join(result.markets))
        table.add_row("Signals detected", str(result.n_signals))
        table.add_row("Implications", str(result.n_implications))
        table.add_row("Alerts generated", str(result.n_alerts))
        table.add_row("Note ID", str(result.note_id))
        table.add_row("LinkedIn draft ID", str(result.linkedin_note_id))
        if result.errors:
            table.add_row("Errors", f"[red]{len(result.errors)}[/red]")
        console.print(table)
