# Agent Architecture

The project implements an AI-assisted workflow for faster, clearer, and more commercially actionable short-term power market intelligence.

The core design principle is simple: the system automates monitoring and drafting, while the analyst remains accountable for conclusions and publication.

## Target Users

| User group | Primary question | Output they need |
|---|---|---|
| CEO / leadership | What changed, why does it matter, and does it affect strategy? | Weekly executive summary, top developments, risk watch |
| Business development | Which market signals create commercial openings? | Why-it-matters section, BESS/flexibility relevance |
| Sales | What client-facing insight can be communicated safely? | Approved daily note excerpt, LinkedIn/client-facing post |
| Asset optimization | Where are charge/discharge/flexibility windows emerging? | Spike alerts, negative-price alerts, BESS implication detail |
| Product | Which recurring patterns should influence product priorities? | Signal frequency, data limitations, workflow gaps |
| External audiences | What is the accessible market takeaway? | Reviewed public insight post |

## Data Flow Diagram

```text
External and demo inputs
  - ENTSO-E Transparency Platform
  - RSS energy news feeds
  - Synthetic price/load/generation fallback
  - Mock market news fallback

        |
        v

1. Ingestion
  src/ingestion/entsoe.py
  src/ingestion/news.py
  src/ingestion/mock.py

        |
        v

2. Cleaning and validation
  src/cleaning/cleaner.py
  - timestamp normalization
  - missing-value handling
  - sanity bounds
  - data quality report

        |
        v

3. Statistical signal detection
  src/detection/anomalies.py
  - negative prices
  - price spikes
  - volatility shifts
  - renewable surges
  - demand drops
  - cross-market spread deviations

        |
        v

4. Optional LLM enrichment
  src/classification/signals.py
  src/llm/prompts.py
  - severity refinement
  - clearer descriptions
  - confidence labels

        |
        v

5. Commercial implication generation
  src/implications/commercial.py
  - BESS dispatch opportunity
  - flexibility relevance
  - trading context
  - risk flag
  - rough revenue estimate

        |
        v

6. Note and alert generation
  src/notes/daily.py
  src/notes/weekly.py
  src/notes/alerts.py
  src/notes/linkedin.py

        |
        v

7. Persistence and human review
  src/storage/database.py
  src/review/streamlit_app.py
  - draft status
  - editable content
  - reviewer checklist
  - approve / approve with edits / reject

        |
        v

8. Distribution integration points
  src/distribution/email.py
  src/distribution/slack.py
  - human-approved notes only
```

## Agent Steps

1. **Data ingestion**: load hourly day-ahead prices, load, generation, and relevant news from configured sources. Fall back to synthetic data for reproducible offline demos.
2. **Data cleaning**: normalize timestamps to UTC, remove invalid values, enforce sanity bounds, deduplicate hourly records, and create quality reports.
3. **Market anomaly detection**: flag price spikes, negative prices, volatility changes, renewable surges, demand drops, and cross-market spread deviations.
4. **News/event extraction**: filter RSS articles for power-market relevance and tag likely affected markets.
5. **Signal classification**: sort and optionally enrich signals with LLM-provided descriptions, severity, and confidence.
6. **Commercial implication generation**: translate market signals into BESS/flexibility implications with clear confidence and risk flags.
7. **Human review layer**: store notes as drafts, expose editable content in Streamlit, and require a reviewer decision.
8. **Final market note creation**: generate daily, weekly, alert, and public-facing drafts.
9. **Optional LinkedIn/public version**: convert a reviewed daily note into a concise external insight post.

## Credible Data Sources

| Source | Use case | Current status |
|---|---|---|
| ENTSO-E Transparency Platform | Day-ahead prices, load, generation | Implemented through `entsoe-py` |
| Curated RSS energy news feeds | News and market events | Implemented |
| Ember | European power and generation context | Recommended extension |
| Open Power System Data | Historical validation and benchmarking | Recommended extension |
| National TSOs | Market-specific operational context | Recommended extension |
| Market operator pages | Day-ahead market reports and reference prices | Recommended extension |
| Official regulators | Regulatory and market structure updates | Recommended extension |
| Reputable energy news sources | Contextual market events | Partially implemented through RSS |
| Company/public market reports | Strategic context | Recommended extension |

## Anomaly Detection Logic

| Signal | Method | Threshold |
|---|---|---|
| Negative price | Hourly threshold | price < 0 EUR/MWh |
| Price spike | Z-score versus recent price distribution plus absolute threshold | z > 2.0 and price > 200 EUR/MWh |
| Volatility shift | Recent 7-day standard deviation versus prior 7-day standard deviation | ratio > 1.5 |
| Renewable surge | Generation above recent distribution threshold | > 90th percentile |
| Demand drop | Load below recent distribution threshold | < 10th percentile |
| Spread anomaly | Cross-market spread Z-score | abs(z) > 2.0 |

These thresholds are transparent and configurable in `src/detection/anomalies.py`. A production deployment should calibrate them against historical labeled events and market-specific baselines.

## Data Schema

The project uses Pydantic models for typed pipeline objects and SQLAlchemy models for persistence.

| Entity | Purpose |
|---|---|
| `PriceObservation` | Hourly day-ahead price by market |
| `LoadObservation` | Hourly load by market |
| `GenerationObservation` | Hourly generation by market and technology |
| `NewsArticle` | Relevant news item with market tags and event type |
| `MarketSignal` | Detected anomaly or market signal |
| `CommercialImplication` | BESS/flexibility/trading/risk interpretation |
| `MarketNote` | Daily, weekly, alert, or external-facing draft |
| SQLAlchemy rows | Durable SQLite/PostgreSQL-compatible persistence |

## Stakeholder Output Formats

| Output | Audience | Purpose |
|---|---|---|
| Daily market note | Leadership, BD, sales, product, optimization | Fast summary of relevant developments |
| Weekly executive summary | CEO / leadership | Strategic weekly pattern recognition |
| Price spike alert | Asset optimization, trading, sales | High-severity operational awareness |
| Negative price alert | Asset optimization, flexibility teams | Charge/flexibility opportunity awareness |
| Commercial implication section | BD, sales, product | Converts market events into "so what" |
| BESS/flexibility relevance section | Optimization, BD | Links price signals to flexibility value |
| LinkedIn/client-facing draft | External audiences | Safe, reviewed public insight |
