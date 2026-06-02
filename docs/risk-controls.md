# Limitations And Risk Controls

This project is a portfolio-grade working prototype. It is designed to show how AI-assisted market intelligence can be built responsibly, not to replace analyst judgment or run live trading decisions.

## Key Risks And Controls

| Risk | Control in this project | Production extension |
|---|---|---|
| LLM hallucination | LLM prompts receive structured inputs and draft only; fallback templates avoid dependency on generated prose | Add citation-level source linking and automated factual consistency checks |
| Unavailable external data | Synthetic market data and mock news fallback keep the workflow runnable offline | Add source health checks, SLA monitoring, and failover source ranking |
| Misleading confidence | Notes include confidence and data limitations | Calibrate confidence against data coverage and historical detector precision |
| Premature publication | Notes are saved as drafts and reviewed in Streamlit | Add role-based approvals and immutable audit logs |
| Alert fatigue | Alerts are severity-gated to significant/critical signals | Add configurable per-market throttling and deduplication windows |
| Weak anomaly calibration | Thresholds are transparent and test-covered | Calibrate against labeled historical events and market-specific baselines |
| Regulatory overreach | The system avoids investment recommendations | Add compliance review for external-facing outputs |
| Data provenance gaps | Pipeline models carry source labels and timestamps | Store source URLs, API request IDs, and transformation logs |
| Currency confusion | UK prices are converted and labeled in notes | Pull daily FX rates from a trusted source instead of static demo rates |
| Public communication leakage | LinkedIn posts are drafts only | Add an external-content policy checker |

## Human-In-The-Loop Policy

The agent does not publish market conclusions automatically. A reviewer must:

1. Inspect generated content.
2. Verify key numerical claims.
3. Review data limitations.
4. Confirm that commercial implications are reasonable.
5. Approve, approve with edits, or reject.

The dashboard stores reviewer name, reviewer notes, edited content, status, and timestamp.

## Known Demo Limitations

- Offline mock data is synthetic and should not be interpreted as real market history.
- RSS classification is keyword-based and may miss relevant regulatory updates.
- The statistical detectors are intentionally interpretable; they are not optimized ML models.
- ENTSO-E availability and data shape can vary by market and endpoint.
- The static GBP/EUR conversion is illustrative in demo mode.
- The project does not bundle database migrations or production secrets management.

## Production Readiness Roadmap

1. Add dedicated regulatory-source ingestion from ACER, Ofgem, BNetzA, CNMC, CREG, and national TSOs.
2. Add historical detector calibration and event backtesting.
3. Add source-level provenance in every note line item.
4. Add role-based approval and immutable audit logs.
5. Add alert throttling per market and signal type.
6. Replace static FX assumptions with ECB or market FX data.
7. Add Airflow or Prefect orchestration for production deployments.
8. Add Power BI or richer Streamlit analytics for longitudinal signal tracking.
