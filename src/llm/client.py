"""LLM client with multi-provider support and graceful fallback.

When no LLM is configured, the client returns None and the pipeline
falls back to template-based generation. This keeps the system runnable
in any environment while still leveraging LLMs when available.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from config.settings import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Thin wrapper around Anthropic Claude (preferred) or OpenAI (fallback)."""

    def __init__(self):
        self.provider: Optional[str] = None
        self._anthropic = None
        self._openai = None

        if settings.has_anthropic:
            try:
                import anthropic
                self._anthropic = anthropic.Anthropic(api_key=settings.anthropic_api_key)
                self.provider = "anthropic"
                logger.info("LLM client: Anthropic Claude")
            except Exception as e:
                logger.warning("Failed to init Anthropic: %s", e)
        if self.provider is None and settings.has_openai:
            try:
                import openai
                self._openai = openai.OpenAI(api_key=settings.openai_api_key)
                self.provider = "openai"
                logger.info("LLM client: OpenAI")
            except Exception as e:
                logger.warning("Failed to init OpenAI: %s", e)

        if self.provider is None:
            logger.info("No LLM configured — using template-based generation fallback.")

    @property
    def available(self) -> bool:
        return self.provider is not None and settings.use_llm

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1500,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> Optional[str]:
        """Call the LLM and return its text output. Returns None on failure."""
        if not self.available:
            return None
        try:
            if self.provider == "anthropic":
                return self._complete_anthropic(
                    system_prompt, user_prompt, max_tokens, temperature
                )
            elif self.provider == "openai":
                return self._complete_openai(
                    system_prompt, user_prompt, max_tokens, temperature, json_mode
                )
        except Exception as e:
            logger.error("LLM call failed: %s", e)
            return None
        return None

    def _complete_anthropic(
        self, system: str, user: str, max_tokens: int, temperature: float
    ) -> str:
        msg = self._anthropic.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return msg.content[0].text

    def _complete_openai(
        self, system: str, user: str, max_tokens: int, temperature: float, json_mode: bool
    ) -> str:
        kwargs: Dict[str, Any] = {
            "model": "gpt-4o",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self._openai.chat.completions.create(**kwargs)
        return resp.choices[0].message.content

    @staticmethod
    def parse_json_response(text: str) -> Optional[Dict[str, Any]]:
        """Extract a JSON object from LLM response text, handling markdown fences."""
        if not text:
            return None
        # Try direct parse
        try:
            return json.loads(text)
        except Exception:
            pass
        # Strip markdown fences
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                pass
        # Greedy brace match
        first = text.find("{")
        last = text.rfind("}")
        if first != -1 and last != -1 and last > first:
            try:
                return json.loads(text[first:last + 1])
            except Exception:
                pass
        return None


# Module-level singleton
_client: Optional[LLMClient] = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client
