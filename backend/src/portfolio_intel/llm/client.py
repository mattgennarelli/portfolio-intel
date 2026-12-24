"""Anthropic client wrapper: prompt caching, model routing, cost logging.

Single entry point for all LLM calls in the system. Every call:
  - Selects model via `routing.model_for(purpose)` unless explicit override
  - Applies prompt caching to system + cached_static_context blocks
  - Logs tokens + cost to llm_costs
  - Optionally retries on transient errors
"""

from __future__ import annotations

import logging
import time
from typing import Any

import anthropic

from ..config import get_settings
from . import cost_tracker
from .caching import assemble_messages_with_cache, system_block
from .retry import with_retries
from .routing import model_for

log = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        s = get_settings()
        self._client = anthropic.Anthropic(api_key=s.anthropic_api_key)

    @with_retries(attempts=4)
    def call(
        self,
        *,
        purpose: str,
        system_prompt: str,
        cached_static_context: str,
        dynamic_context: str,
        instruction: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float | None = None,
        ticker: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Single message turn with structured 3-layer prompt cache.

        Returns: {text, model, usage, cost_usd, latency_ms}
        """
        cost_tracker.assert_within_budget()
        chosen_model = model or model_for(purpose)
        system = [system_block(system_prompt, cache=True)]
        messages = assemble_messages_with_cache(
            cached_static_context=cached_static_context,
            dynamic_context=dynamic_context,
            instruction=instruction,
        )

        t0 = time.monotonic()
        # Opus 4.7 and later reject sampling parameters with a 400, so only send
        # temperature when a caller asks for it on a model that accepts it.
        sampling = {} if temperature is None else {"temperature": temperature}
        resp = self._client.messages.create(
            model=chosen_model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            **sampling,
        )
        latency_ms = int((time.monotonic() - t0) * 1000)

        usage = resp.usage
        input_tokens = getattr(usage, "input_tokens", 0)
        output_tokens = getattr(usage, "output_tokens", 0)
        cached_input_tokens = getattr(usage, "cache_read_input_tokens", 0) or 0
        cache_write_tokens = getattr(usage, "cache_creation_input_tokens", 0) or 0

        cost = cost_tracker.estimate_cost(
            model=chosen_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached_input_tokens,
            cache_write_tokens=cache_write_tokens,
        )
        cost_tracker.log_cost(
            purpose=purpose,
            model=chosen_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached_input_tokens,
            cost_usd=cost,
            batch_api=False,
            latency_ms=latency_ms,
            ticker=ticker,
            metadata={**(metadata or {}), "cache_write_tokens": cache_write_tokens},
        )

        text = ""
        for block in resp.content:
            if getattr(block, "type", None) == "text":
                text += block.text

        return {
            "text": text,
            "model": chosen_model,
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cached_input_tokens": cached_input_tokens,
                "cache_write_tokens": cache_write_tokens,
            },
            "cost_usd": cost,
            "latency_ms": latency_ms,
        }
