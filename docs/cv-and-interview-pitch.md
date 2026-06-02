# CV Bullets And Interview Pitch

## CV Bullets

- Built an AI-assisted market intelligence workflow for five European power markets (DE, AT, BE, ES, UK), combining day-ahead price monitoring, anomaly detection, news context, and BESS/flexibility implications.
- Implemented a Python pipeline covering ingestion, cleaning, statistical signal detection, optional LLM enrichment, stakeholder-ready note generation, persistence, and human review.
- Designed transparent anomaly logic for negative prices, price spikes, volatility shifts, renewable surges, demand drops, and cross-market spread deviations, with test coverage for core detection and cleaning behavior.
- Integrated ENTSO-E as a real-data path and synthetic data as an offline fallback, enabling the full workflow to run reproducibly without external credentials.
- Created daily market notes, weekly executive summaries, spike alerts, negative-price alerts, and client-facing insight drafts, all gated by a Streamlit review dashboard.
- Added a human-in-the-loop approval workflow with editable drafts, reviewer notes, approval status, and persistence in a SQLite/PostgreSQL-compatible data model.
- Documented risk controls, data limitations, prompt-chain design, and brief alignment to show how AI can accelerate analyst work without removing expert judgment.

## 60-Second Interview Pitch

> "I built an AI-assisted market intelligence workflow for short-term European power markets. It monitors Germany, Austria, Belgium, Spain, and the UK, ingests day-ahead prices and market news, detects negative prices, spikes, volatility shifts, renewable surges, demand drops, and cross-market spread anomalies, then turns those signals into concise market notes.
>
> The important design choice is that the AI does not publish conclusions. It drafts. A human analyst reviews, edits, approves, or rejects the output in a Streamlit dashboard. That keeps the workflow fast while preserving accountability.
>
> For a company like enspired, the value is speed and commercial relevance. Leadership gets a concise view of what changed. Commercial teams get 'why it matters'. Asset optimization teams see where BESS and flexibility opportunities may be emerging. The system is also transparent: every note includes confidence, data limitations, and a recommended follow-up.
>
> I built it as a portfolio project because it demonstrates exactly how I think market intelligence should evolve: not generic AI hype, but practical automation that helps experts produce better insight faster."

## Short Interview Version

> "This project shows how I would use AI to accelerate market intelligence without replacing analyst judgment. It monitors short-term power market signals, detects anomalies, drafts stakeholder-ready notes, and forces a human review before anything is shared. The goal is faster, clearer, more commercially useful intelligence for a BESS and flexibility-focused energy company."
