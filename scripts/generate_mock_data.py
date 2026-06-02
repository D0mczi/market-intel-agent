#!/usr/bin/env python
"""Generate synthetic baseline data for testing without external APIs."""
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config.markets import MARKETS  # noqa: E402
from src.ingestion.mock import MockIngestor  # noqa: E402
from src.storage import database as db  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def main(days: int = 30):
    end = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    mock = MockIngestor()
    db.init_db()
    n_prices = 0
    n_load = 0
    n_gen = 0
    with db.get_session() as session:
        for market in MARKETS:
            pdf = mock.fetch_day_ahead_prices(market, start, end)
            ldf = mock.fetch_load(market, start, end)
            gdf = mock.fetch_generation(market, start, end)
            n_prices += db.save_prices(session, pdf)
            for _, row in ldf.iterrows():
                session.add(db.LoadRow(
                    market=row["market"],
                    timestamp_utc=row["timestamp_utc"],
                    load_mw=float(row["load_mw"]),
                    source=row.get("source", "MOCK"),
                ))
                n_load += 1
            for _, row in gdf.iterrows():
                session.add(db.GenerationRow(
                    market=row["market"],
                    technology=row["technology"],
                    timestamp_utc=row["timestamp_utc"],
                    generation_mw=float(row["generation_mw"]),
                    is_forecast=False,
                    source=row.get("source", "MOCK"),
                ))
                n_gen += 1
            session.commit()
    print(f"Generated: {n_prices} prices, {n_load} load, {n_gen} generation rows across {len(MARKETS)} markets ({days} days)")


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    main(days=days)
