# Prompt Chain

The prompt chain is designed to make the LLM an analyst assistant, not an autonomous publisher. Statistical detectors produce grounded inputs first; the LLM can refine descriptions, summarize context, and draft notes, but every output remains a draft until reviewed.

The canonical prompt definitions live in `src/llm/prompts.py`.

## Chain Overview

```text
Cleaned data and detected signals
        |
        v
Data quality checker
        |
        v
Market signal detector / classifier
        |
        v
News summarizer
        |
        v
Commercial implication analyst
        |
        v
Daily or weekly note writer
        |
        v
LinkedIn/client-facing version writer
        |
        v
Human reviewer checklist
```

## System Prompt

The agent's system prompt establishes six rules:

1. Accuracy over speed.
2. Commercial relevance.
3. Conciseness.
4. Structured thinking.
5. Appropriate confidence.
6. Human review required.

It also constrains the market scope to DE, AT, BE, ES, and UK, requires prices in EUR/MWh, and requires data limitations in every note.

## Prompt Roles

| Prompt | Role | Output |
|---|---|---|
| `DATA_QUALITY_PROMPT` | Check completeness, timezone, unit, stale data, and sanity issues | Strict JSON quality report |
| `SIGNAL_DETECTION_PROMPT` | Refine pre-detected statistical signals | Strict JSON signals with severity and confidence |
| `NEWS_SUMMARIZER_PROMPT` | Classify relevant energy news | Strict JSON relevant events |
| `COMMERCIAL_IMPLICATION_PROMPT` | Translate signals into BESS/flexibility implications | Strict JSON implications |
| `DAILY_NOTE_PROMPT` | Draft daily market note | Stakeholder-ready daily note |
| `WEEKLY_NOTE_PROMPT` | Draft executive weekly note | Weekly summary |
| `LINKEDIN_PROMPT` | Convert note into external-facing post | 150-250 word draft |
| `HUMAN_REVIEW_CHECKLIST_PROMPT` | Guide analyst review | Approval checklist |

## Human Reviewer Checklist

Before approving a note, the reviewer should confirm:

- Prices and timestamps match source data.
- Signal severity is reasonable.
- Commercial implications do not overstate certainty.
- No investment recommendations are included.
- Confidence level and data limitations are present.
- External-facing text does not disclose internal or proprietary context.
- The note is appropriate for the target audience.

The Streamlit dashboard surfaces this checklist in the approval panel so the review step is operational, not only documented.

## Example Daily Note Skeleton

```text
enspired - DAILY MARKET INTELLIGENCE NOTE
Date: 2026-06-01
Markets: DE, AT, BE, ES, UK

TOP 3 MARKET EVENTS
1. ...
2. ...
3. ...

KEY PRICE MOVEMENTS
  Market | Base | Peak | vs. Prior Day

NEGATIVE PRICE EVENTS
...

PRICE SPIKES
...

RENEWABLE / DEMAND CONTEXT
...

COMMERCIAL IMPLICATION
...

BESS / FLEXIBILITY RELEVANCE
...

CONFIDENCE LEVEL
...

DATA LIMITATIONS
...

RECOMMENDED FOLLOW-UP
1. ...
2. ...
3. ...
```

## Example Weekly Note Skeleton

```text
enspired - WEEKLY EXECUTIVE SUMMARY
Week of: 2026-05-26 to 2026-06-01
Markets: DE, AT, BE, ES, UK

WEEK IN BRIEF
...

TOP 5 DEVELOPMENTS
...

WEEK-ON-WEEK AGGREGATE
...

NEGATIVE PRICE SUMMARY
...

VOLATILITY WATCH
...

COMMERCIAL OUTLOOK
...

NEXT WEEK WATCH
...
```
