#!/usr/bin/env python
"""Run the weekly market intelligence pipeline (re-runs daily for the last 7 days)."""
import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.pipeline import MarketIntelPipeline  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    parser = argparse.ArgumentParser(description="Run weekly market intel pipeline")
    parser.add_argument(
        "--end-date", type=str, default=None,
        help="End date of the week (ISO format, default: yesterday)",
    )
    parser.add_argument(
        "--markets", type=str, nargs="+", default=None,
        help="Markets to cover",
    )
    parser.add_argument(
        "--no-llm", action="store_true",
        help="Disable LLM enrichment",
    )
    args = parser.parse_args()

    end_date = args.end_date or (date.today() - timedelta(days=1)).isoformat()
    pipeline = MarketIntelPipeline(use_llm=not args.no_llm)
    result = pipeline.run_daily(end_date, markets=args.markets)

    print("\n" + "=" * 70)
    print("WEEKLY EXECUTIVE SUMMARY")
    print("=" * 70)
    print(result.weekly_content)


if __name__ == "__main__":
    main()
