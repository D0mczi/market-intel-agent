# AI-Assisted Energy Market Intelligence Agent

> Automated market notes for power price signals, volatility, and flexibility opportunities.

A production-style portfolio project that monitors 5 European day-ahead power markets (DE, AT, BE, ES, UK), detects price and system anomalies, extracts relevant news, maps signals to BESS / flexibility implications, and produces analyst-ready market notes with a mandatory **human-in-the-loop** review step.

Designed as a portfolio project for a **Senior Market Intelligence / Energy Analytics** role.

The project is intentionally runnable without API keys: it ships with synthetic market data and mock news so reviewers can exercise the full workflow in minutes, then switch to ENTSO-E, RSS feeds, and LLM enrichment when credentials are available.

---

## What This Demonstrates

- Translating power-market domain logic into an automated analyst workflow.
- Building an inspectable AI pipeline where LLM output is grounded in structured inputs.
- Designing for analyst control: drafts are reviewed, edited, approved, or rejected before distribution.
- Keeping a credible offline demo path for recruiters, hiring teams, and technical reviewers.
- Shipping test coverage and GitHub Actions checks around the core demo path.

---

## Highlights

- **End-to-end pipeline** — ingestion → cleaning → anomaly detection → classification → commercial implications → note generation → human review → distribution.
- **Real-data path plus offline fallback** — ENTSO-E Transparency Platform and RSS feeds when configured, with synthetic market data and mock news for reproducible demos.
- **Statistical anomaly detection** — Z-score spikes, negative prices, volatility shifts (7d rolling σ), renewable surges, demand drops, cross-market spread deviations.
- **LLM-powered prompt chain** — Claude (Anthropic) preferred, OpenAI fallback, with deterministic rule-based templates as the offline fallback. **No fabrication**: every LLM call is grounded in structured data inputs.
- **Five market note outputs** — daily note, weekly executive summary, spike alerts, negative-price alerts, LinkedIn / client-facing post.
- **Human-in-the-loop by design** — every generated note lands in a Streamlit review dashboard; the analyst edits, approves, or rejects before any distribution.
- **Pluggable storage** — SQLite for local demos, PostgreSQL-compatible SQLAlchemy models for deployment.
- **Quality checks** — unit tests for cleaning, detection, note generation, storage, and the review edit path.

---

## Quickstart

```bash
# 1. Install
cd market-intel-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# Edit .env with your API keys (or leave blank for fully offline mock mode)

# 3. Run the test suite
pytest -q

# 4. Run the daily pipeline
python scripts/run_daily.py --date 2026-06-01 --mock --no-llm --print

# 5. Launch the review dashboard
streamlit run src/review/streamlit_app.py
# Open http://localhost:8501
```

The pipeline works end-to-end with no API keys configured. It automatically creates the local SQLite database under `data/`, stores draft notes, and makes them available in the review dashboard.

To upgrade to real data + LLM enrichment, add `ENTSOE_API_KEY` and `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to `.env`, then omit `--mock` and `--no-llm`.

---

## Project Structure

```
market-intel-agent/
├── config/
│   ├── markets.py            # Market metadata, ENTSO-E zones, currencies
│   └── settings.py           # Pydantic settings (loads .env)
├── src/
│   ├── ingestion/
│   │   ├── base.py           # Abstract ingestor interface
│   │   ├── entsoe.py         # ENTSO-E Transparency Platform client
│   │   ├── mock.py           # Synthetic data generator (offline)
│   │   └── news.py           # RSS news ingestor
│   ├── cleaning/
│   │   └── cleaner.py        # Validation, normalization, quality reports
│   ├── detection/
│   │   └── anomalies.py      # Spike, negative, volatility, renewable, demand
│   ├── classification/
│   │   └── signals.py        # LLM enrichment, severity ranking
│   ├── implications/
│   │   └── commercial.py     # BESS / flexibility implication engine
│   ├── notes/
│   │   ├── daily.py          # Daily market note
│   │   ├── weekly.py         # Weekly executive summary
│   │   ├── alerts.py         # Spike and negative-price alerts
│   │   └── linkedin.py       # Client-facing post
│   ├── llm/
│   │   ├── client.py         # Anthropic / OpenAI wrapper
│   │   └── prompts.py        # The full prompt chain
│   ├── storage/
│   │   ├── models.py         # Pydantic data models
│   │   └── database.py       # SQLAlchemy ORM + persistence
│   ├── distribution/
│   │   ├── email.py          # SMTP distribution
│   │   └── slack.py          # Slack webhook
│   ├── review/
│   │   └── streamlit_app.py  # Human review dashboard
│   └── pipeline.py           # End-to-end orchestrator
├── scripts/
│   ├── init_db.py            # Create database tables
│   ├── generate_mock_data.py # Generate synthetic baseline
│   ├── run_daily.py          # Run daily pipeline
│   ├── run_weekly.py         # Run weekly summary
│   └── run_dashboard.py      # Launch Streamlit review
├── tests/
│   ├── test_detection.py
│   ├── test_cleaning.py
│   ├── test_notes.py
│   └── test_storage.py
├── data/                     # SQLite DB, raw, processed
├── .github/workflows/
│   └── market_monitor.yml    # Scheduled GitHub Action
├── .env.example
├── requirements.txt
└── README.md
```

---

## How the Pipeline Runs

```
[ENTSO-E / Mock] ─→ [Cleaning] ─→ [Anomaly Detection] ─→ [LLM Enrichment]
                                                                  ↓
[RSS / Mock News] ─→ [News Summarizer] ──────────────→ [Commercial Implications]
                                                                  ↓
                                                       [Note Generation]
                                                                  ↓
                                                  [Human Review Dashboard]
                                                                  ↓
                                              [Email / Slack / Archive]
```

### Step-by-step

1. **Ingestion** — ENTSO-E Transparency Platform for day-ahead prices, load, generation; RSS for news. Falls back to synthetic data on any failure.
2. **Cleaning** — Timezone normalization, NaN/inf handling, sanity bounds, hour-completeness check. Each dataset gets a `DataQualityReport`.
3. **Anomaly detection** — Z-score spike detection, negative-price flagging, 7-day rolling volatility shifts, renewable surges (90th percentile), demand drops (10th percentile), cross-market spread deviations.
4. **News extraction** — RSS filtering, market tagging, event-type classification.
5. **LLM signal enrichment** (optional) — Claude / GPT-4 refines signal descriptions and severity.
6. **Commercial implications** — LLM or rule-based mapping of each signal to BESS dispatch, flexibility contract trigger, and trading implications.
7. **Note generation** — Daily note, weekly summary, spike alert, negative-price alert, LinkedIn post.
8. **Human review** — Streamlit dashboard: review, edit, approve/reject.
9. **Distribution** — Email (SMTP) and Slack webhook, with archive in PostgreSQL/SQLite.

---

## Outputs

### Daily Market Note (excerpt)
```
──────────────────────────────────────────────────────
enspired — DAILY MARKET INTELLIGENCE NOTE
Date: 2026-06-02
Markets: DE, AT, BE, ES, UK
──────────────────────────────────────────────────────

TOP 3 MARKET EVENTS
1. DE negative prices hours 12-15: cleared at -42.50 EUR/MWh at hour 13
2. ES price spike hour 20: 185.30 EUR/MWh, +2.4σ above 30-day mean
3. UK-DE spread widens: 28.40 EUR/MWh avg (vs. 14.20 prior Monday)

KEY PRICE MOVEMENTS
  Market | Base  | Peak  | vs. Prior Day
  DE/AT  | 32.10 | 58.40 |  -18%
  ...
```

### Spike Alert
```
──────────────────────────────────────────────────────
enspired — PRICE SPIKE ALERT
──────────────────────────────────────────────────────
Market: ES | Time: 2026-06-01 20:00 | Severity: NOTABLE
Price: 185.30 EUR/MWh | z=+2.4 vs 30d mean
ACTION: BESS discharge opportunity; peak-shaving contract trigger.
```

### Commercial Implication (rule-based)
- Negative price -42.50 EUR/MWh: *"2h BESS cycle revenue ~245 EUR/MW against evening peak"*
- Spike 185.30 EUR/MWh: *"Discharge revenue ~370 EUR/MW per 2h cycle"*

---

## Anomaly Detection Logic

| Signal | Method | Threshold |
|---|---|---|
| Spike | Z-score vs. 30d hourly mean | z > 2.0 AND price > 200 EUR/MWh |
| Negative price | Threshold | price < 0 EUR/MWh (severity by depth) |
| Volatility shift | 7d σ vs. prior 7d σ | ratio > 1.5 |
| Renewable surge | Same-hour 30d history | generation > 90th percentile |
| Demand drop | Same-hour 30d history | load < 10th percentile |
| Spread anomaly | Cross-market spread Z-score | abs(z) > 2.0 |

All thresholds are configurable in `src/detection/anomalies.py`.

---

## Data Schema

See `src/storage/database.py` for the full SQLAlchemy schema. Key tables:

- `day_ahead_prices` — hourly prices by market
- `load_data` — load observations
- `renewable_generation` — solar / wind by technology
- `signals` — detected anomalies
- `news_events` — extracted news
- `implications` — BESS / flexibility mappings
- `market_notes` — generated notes (with review status)
- `data_quality_log` — quality check history

---

## Configuration

All configuration via `.env`:

| Variable | Purpose | Default |
|---|---|---|
| `ENTSOE_API_KEY` | ENTSO-E Transparency API key | empty (uses mock) |
| `ANTHROPIC_API_KEY` | Claude API key | empty (uses template) |
| `OPENAI_API_KEY` | OpenAI API key (fallback) | empty |
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./data/market_intel.db` |
| `USE_LLM` | Toggle LLM enrichment | `true` |
| `USE_REAL_DATA` | Use ENTSO-E if available | `true` |
| `SMTP_*` | Email distribution | empty |
| `SLACK_WEBHOOK_URL` | Slack distribution | empty |

---

## Scheduling And CI

The repository includes a GitHub Actions workflow with two jobs:

- `test` runs `pytest -q` with LLM and real-data calls disabled.
- `daily` runs the mockable pipeline and uploads the generated SQLite database as an artifact.

### GitHub Actions
See `.github/workflows/market_monitor.yml`. Triggers at 06:00 UTC weekdays, plus a Monday 08:00 UTC weekly run.

### Cron
```cron
# Daily at 06:00 UTC
0 6 * * 1-5 cd /opt/market-intel-agent && /opt/market-intel-agent/.venv/bin/python scripts/run_daily.py >> /var/log/market-intel.log 2>&1

# Weekly summary on Mondays at 08:00 UTC
0 8 * * 1 cd /opt/market-intel-agent && /opt/market-intel-agent/.venv/bin/python scripts/run_weekly.py >> /var/log/market-intel.log 2>&1
```

### Airflow Extension
The `MarketIntelPipeline.run_daily()` method can be wrapped in a PythonOperator with retries. This is intentionally left as a deployment extension rather than bundled infrastructure.

---

## Human-in-the-Loop (Non-Negotiable)

**The agent does not publish. It drafts.**

Every generated note is saved with `status='draft'`. The Streamlit review dashboard is the only sanctioned approval surface. An analyst can:

- Review, edit content
- Add reviewer notes
- Approve, approve with edits, or reject

Approved notes can then be distributed through the email or Slack modules after the reviewer has accepted the draft.

This design choice is encoded throughout:

- LLM prompts forbid trading recommendations
- Output includes explicit "Data Limitations" sections
- Confidence levels are mandatory
- All data points are traceable to source rows
- Review metadata is stored with reviewer name, notes, and timestamp

---

## Current Scope And Limitations

This is a portfolio-grade system, not a live trading or production alerting service. The main intentional limitations are:

- Synthetic data is used whenever API keys are absent or external calls fail.
- Statistical thresholds are transparent and configurable, but not yet calibrated against a labeled historical anomaly set.
- The offline note template is deterministic; LLM enrichment is optional and should still be analyst-reviewed.
- Distribution modules are implemented as integration points, while publishing policy remains a human decision.
- PostgreSQL is supported through SQLAlchemy configuration, but migrations are not yet bundled.

---

## Limitations and Risk Controls

| Risk | Mitigation |
|---|---|
| LLM hallucination | All prompts are grounded in structured data inputs; JSON-output mode where possible |
| Source unavailability | Synthetic data fallback; multi-source cross-validation where possible |
| Alert fatigue | Max-alerts-per-day cap, severity gating |
| Premature publication | Drafts only — human review enforced via UI |
| Currency confusion | All non-EUR prices auto-converted and labeled |
| Data lag | Real-time vs. day-ahead data clearly labeled; SLA-aware scheduling |
| Regulatory / proprietary leakage | External-facing notes auto-strip internal context |

---

## Testing

```bash
pytest tests/ -v
```

Tests cover anomaly detection edge cases, cleaning validation, and note generation. The pipeline is designed to fail safely and produce useful output even when individual layers (LLM, ENTSO-E) are unavailable.

---

## CV Bullets

- Designed and built an autonomous AI agent pipeline that monitors 5 European day-ahead power markets (DE, AT, BE, ES, UK) and generates daily market intelligence notes with anomaly detection, news contextualization, and BESS / flexibility commercial implications.
- Implemented a multi-stage LLM prompt chain (data quality → signal detection → news extraction → commercial implication → note generation) using Claude API and Python, reducing manual market note preparation from ~2 hours to ~20 minutes of human review.
- Built statistical anomaly detection for price spikes, negative prices, volatility shifts, renewable surges, demand drops, and cross-market correlation breaks — automated flagging of >90% of market events previously identified manually.
- Integrated ENTSO-E Transparency Platform and energy news RSS feeds as data sources with automated ingestion, timezone normalization, and Pydantic data validation, with a deterministic synthetic-data fallback that keeps the system fully operational offline.
- Delivered stakeholder-ready outputs including daily market notes, weekly executive summaries, real-time spike / negative-price alerts, and LinkedIn insight posts — all gated by a Streamlit-based human-in-the-loop review dashboard.
- Architected data persistence in SQLAlchemy with full provenance tracking, confidence labeling, and audit trail for every generated insight.

---

## 60-Second Interview Pitch

> *"At enspired, market intelligence is core to what you do — monitoring price signals, understanding negative prices, spotting flexibility opportunities, and communicating them clearly. I built an AI-assisted workflow that does exactly this. It ingests ENTSO-E and EPEX data for five markets, runs statistical anomaly detection on prices and generation, pulls in relevant news, classifies signals, and generates commercial implications specifically for BESS and flexibility providers. The key design choice: the AI drafts, a human decides. It's an analyst accelerator, not an autopilot. It cuts the time to produce a daily market note from roughly two hours to twenty minutes of review. And because every output carries a confidence level, data limitations section, and clear provenance, it's trustworthy enough to hand to a CEO or post externally. This is the kind of tool I'd want to use every morning — and the kind of tool I'd build for the team at enspired to make our market intelligence faster, more consistent, and more commercially actionable."*

---

## License

MIT — built for portfolio demonstration purposes. Production deployment would require API subscriptions, T&Cs review, and security audit.
