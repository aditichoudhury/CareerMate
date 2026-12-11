"""Single wrapper around the Anthropic API.

Responsibilities: key handling from env, retries with backoff, robust JSON extraction,
and an explicit dry-run switch (no network calls, callers use their heuristic path).
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from ..config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    """Raised when an LLM call is needed but no API key is configured or dry-run is on."""


def extract_json(text: str) -> Any:
    """Parse JSON from a model reply, tolerating code fences and surrounding prose."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = min((i for i in (text.find("{"), text.find("[")) if i != -1), default=-1)
    if start == -1:
        raise ValueError("no JSON found in model output")
    opener = text[start]
    closer = "}" if opener == "{" else "]"
    end = text.rfind(closer)
    if end <= start:
        raise ValueError("unterminated JSON in model output")
    return json.loads(text[start : end + 1])


class LLMClient:
    def __init__(self, dry_run: bool | None = None, client: Any | None = None):
        s = get_settings()
        self.settings = s
        self.dry_run = s.llm_dry_run if dry_run is None else dry_run
        self._client = client  # injectable for tests

    @property
    def available(self) -> bool:
        if self.dry_run:
            return False
        return self._client is not None or bool(self.settings.anthropic_api_key)

    def _get_client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        return self._client

    def complete(self, system: str, user: str, max_tokens: int = 2000, temperature: float = 0.2) -> str:
        if not self.available:
            raise LLMUnavailable("LLM disabled (dry-run) or ANTHROPIC_API_KEY not set")
        client = self._get_client()
        last: Exception | None = None
        for attempt in range(self.settings.llm_max_retries):
            try:
                msg = client.messages.create(
                    model=self.settings.anthropic_model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            except Exception as exc:  # network/rate-limit/overload
                last = exc
                wait = 2**attempt
                log.warning("LLM call failed (%s); retry in %ss", exc, wait)
                time.sleep(wait)
        raise RuntimeError(f"LLM call failed after retries: {last}")

    def complete_json(self, system: str, user: str, max_tokens: int = 2000) -> Any:
        system = system + "\n\nRespond with a single valid JSON value and nothing else."
        raw = self.complete(system, user, max_tokens=max_tokens)
        try:
            return extract_json(raw)
        except ValueError:
            # one repair attempt
            raw = self.complete(system, user + "\n\nYour previous reply was not valid JSON. Return only JSON.", max_tokens)
            return extract_json(raw)


def get_llm(dry_run: bool | None = None) -> LLMClient:
    return LLMClient(dry_run=dry_run)
