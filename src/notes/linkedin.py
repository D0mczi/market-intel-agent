"""LinkedIn / client-facing post generator."""
from __future__ import annotations

import logging
from typing import List

from src.llm.client import get_llm
from src.llm.prompts import SYSTEM_PROMPT, LINKEDIN_PROMPT
from src.storage.models import MarketNote, NewsArticle

logger = logging.getLogger(__name__)


FALLBACK_LINKEDIN_TEMPLATE = """Today's European power markets:

{headline}

{insight}

{data_point}

The pattern matters: {trend}

What's your take on {question}?
"""


def generate_linkedin_post(
    daily_note: MarketNote, news: List[NewsArticle]
) -> MarketNote:
    """Generate a 150-250 word LinkedIn / external post from the daily note."""
    llm = get_llm()
    if not llm.available:
        # Template-based fallback
        headline = news[0].headline if news else "European power markets showed notable dynamics today."
        content = FALLBACK_LINKEDIN_TEMPLATE.format(
            headline=headline,
            insight="Renewable generation and gas price dynamics continue to drive price formation across DE, AT, BE, ES, and UK.",
            data_point="(See today's daily note for full numerical detail.)",
            trend="increasing intraday volatility around renewable peak hours",
            question="the role of battery storage in capturing negative price windows",
        )
        return MarketNote(
            note_date=daily_note.note_date,
            note_type="linkedin",
            markets=daily_note.markets,
            content=content,
            linked_signals=daily_note.linked_signals,
            confidence="medium",
            data_limitations="Template-based external post; human review required.",
            status="draft",
        )

    prompt = LINKEDIN_PROMPT.format(note=daily_note.content)
    text = llm.complete(SYSTEM_PROMPT, prompt, max_tokens=500)
    content = text or "(LLM returned empty — manual post required.)"

    return MarketNote(
        note_date=daily_note.note_date,
        note_type="linkedin",
        markets=daily_note.markets,
        content=content,
        linked_signals=daily_note.linked_signals,
        confidence="medium",
        data_limitations="AI-drafted external post. Human review required before publishing.",
        status="draft",
    )
