"""End-to-end LLM smoke test: one Anthropic call, cost-logged, schema-validated.

Exercises LLMClient + caching + cost_tracker + llm_costs persistence.
Cheap (~$0.001) — uses Haiku for a one-sentence task.

Usage:
    python scripts/smoke_llm.py
"""

from __future__ import annotations

from portfolio_intel.config import get_settings
from portfolio_intel.llm.client import LLMClient


def main() -> None:
    s = get_settings()
    llm = LLMClient()
    result = llm.call(
        purpose="news_classification",  # routes to Haiku
        system_prompt="You answer with one short sentence.",
        cached_static_context="Context: this is a smoke test of the LLM client.",
        dynamic_context="No additional context.",
        instruction="Say 'pipeline ok' and the current model name.",
        model=s.anthropic_model_haiku,
        max_tokens=64,
    )
    print(f"model:        {result['model']}")
    print(f"latency_ms:   {result['latency_ms']}")
    print(f"input_tok:    {result['usage']['input_tokens']}")
    print(f"output_tok:   {result['usage']['output_tokens']}")
    print(f"cached_tok:   {result['usage']['cached_input_tokens']}")
    print(f"cost_usd:     ${result['cost_usd']:.6f}")
    print(f"text:         {result['text']}")


if __name__ == "__main__":
    main()
