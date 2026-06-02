#!/usr/bin/env python
"""Run the daily market intelligence pipeline."""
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
    parser = argparse.ArgumentParser(description="Run daily market intel pipeline")
    parser.add_argument(
        "--date", type=str, default=None,
        help="Target date (ISO format, default: yesterday)",
    )
    parser.add_argument(
        "--markets", type=str, nargs="+", default=None,
        help="Markets to cover (default: DE AT BE ES UK)",
    )
    parser.add_argument(
        "--no-llm", action="store_true",
        help="Disable LLM enrichment (use template-based fallback)",
    )
    parser.add_argument(
        "--mock", action="store_true",
        help="Use mock data even if ENTSO-E is configured",
    )
    parser.add_argument(
        "--print", action="store_true",
        help="Print the generated daily note to stdout",
    )
    args = parser.parse_args()

    target_date = args.date or (date.today() - timedelta(days=1)).isoformat()
    pipeline = MarketIntelPipeline(
        use_llm=not args.no_llm,
        use_real_data=not args.mock,
    )
    result = pipeline.run_daily(target_date, markets=args.markets)
    if args.print and result.note_content:
        print("\n" + "=" * 70)
        print("DAILY NOTE")
        print("=" * 70)
        print(result.note_content)


if __name__ == "__main__":
    main()
