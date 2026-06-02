# Brief Alignment

This document maps the original portfolio brief to the implemented project. It is intended for hiring teams and technical reviewers who want to see how the repository demonstrates AI-assisted market intelligence work.

## Coverage Summary

| Brief requirement | Implementation status | Where to inspect |
|---|---:|---|
| AI-assisted European power market monitoring agent | Implemented | `src/pipeline.py`, `README.md` |
| Germany, Austria, Belgium, Spain, UK | Implemented | `config/markets.py` |
| Day-ahead price monitoring | Implemented | `src/ingestion/entsoe.py`, `src/ingestion/mock.py` |
| Negative price events | Implemented | `src/detection/anomalies.py`, `src/notes/alerts.py` |
| Price spikes | Implemented | `src/detection/anomalies.py`, `src/notes/alerts.py` |
| Volatility changes | Implemented | `src/detection/anomalies.py` |
| Renewable generation changes | Implemented when data is available, mocked offline | `src/ingestion/entsoe.py`, `src/ingestion/mock.py` |
| Demand/load changes | Implemented when data is available, mocked offline | `src/ingestion/entsoe.py`, `src/ingestion/mock.py` |
| Relevant market news | Implemented through curated RSS feeds plus mock fallback | `src/ingestion/news.py` |
| Regulatory or market structure updates | Partially implemented through RSS classification; dedicated regulatory-source ingestion is a roadmap item | `src/ingestion/news.py`, `docs/risk-controls.md` |
| Commercial implications for BESS/flexibility | Implemented | `src/implications/commercial.py` |
| Data ingestion | Implemented | `src/ingestion/` |
| Data cleaning | Implemented | `src/cleaning/cleaner.py` |
| Market anomaly detection | Implemented | `src/detection/anomalies.py` |
| News/event extraction | Implemented | `src/ingestion/news.py` |
| Signal classification | Implemented, optional LLM enrichment | `src/classification/signals.py` |
| Commercial implication generation | Implemented | `src/implications/commercial.py` |
| Human review layer | Implemented | `src/review/streamlit_app.py` |
| Final market note creation | Implemented | `src/notes/` |
| LinkedIn/client-facing version | Implemented | `src/notes/linkedin.py` |
| Daily note | Implemented | `src/notes/daily.py` |
| Weekly executive summary | Implemented | `src/notes/weekly.py` |
| Spike alert | Implemented | `src/notes/alerts.py` |
| Negative price alert | Implemented | `src/notes/alerts.py` |
| "Why it matters" / commercial teams | Implemented through commercial implication sections | `src/implications/commercial.py`, `src/notes/daily.py` |
| BESS/flexibility relevance | Implemented | `src/notes/daily.py`, `src/implications/commercial.py` |
| Market note template sections | Implemented | `src/notes/daily.py` |
| Prompt chain | Implemented and documented | `src/llm/prompts.py`, `docs/prompt-chain.md` |
| Example system prompt | Implemented | `src/llm/prompts.py`, `docs/prompt-chain.md` |
| Example daily note | Available through mock run | `python scripts/run_daily.py --mock --no-llm --print` |
| Example weekly note | Available through weekly script | `python scripts/run_weekly.py --mock --no-llm` |
| Anomaly detection logic | Implemented and documented | `src/detection/anomalies.py`, `docs/architecture.md` |
| Data schema | Implemented and documented | `src/storage/models.py`, `src/storage/database.py`, `docs/architecture.md` |
| Limitations and risk controls | Documented | `docs/risk-controls.md` |
| CV bullets | Documented | `docs/cv-and-interview-pitch.md` |
| 60-second interview pitch | Documented | `docs/cv-and-interview-pitch.md` |

## What Is Deliberately Demo-Scoped

This repository is designed as a portfolio-grade working prototype. It demonstrates the operating model, not a fully deployed trading intelligence service.

- Synthetic data is used when API keys are absent, so the reviewer can run the full workflow offline.
- ENTSO-E and RSS are implemented as real-data paths; Ember, Open Power System Data, national TSO pages, market operator pages, and regulatory sources are documented as credible extensions.
- LLM outputs are optional and always draft-only.
- Distribution modules are present as integration points, but publication remains a human decision.
- PostgreSQL-compatible persistence is supported through SQLAlchemy configuration, while database migrations are left as a deployment extension.

## Best Reviewer Flow

1. Read `README.md` for the project overview.
2. Run `pytest -q`.
3. Run `python scripts/run_daily.py --date 2026-06-01 --mock --no-llm --print`.
4. Run `streamlit run src/review/streamlit_app.py`.
5. Inspect the generated draft, reviewer checklist, and approval flow.
6. Review `docs/architecture.md`, `docs/prompt-chain.md`, and `docs/risk-controls.md` for the design rationale.
