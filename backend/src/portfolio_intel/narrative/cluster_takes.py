"""Phase 2: cluster qualitative takes about a ticker into themes via Haiku."""

from __future__ import annotations

from typing import Any

from ..llm.client import LLMClient


SYSTEM = (
    "You group short investment commentary into 3-7 themes. "
    "Output JSON: {\"themes\": [{\"name\": str, \"summary\": str, \"example_count\": int}]}. "
    "No prose."
)


def cluster_takes(ticker: str, takes: list[str]) -> dict[str, Any]:
    if not takes:
        return {"ticker": ticker, "themes": []}
    llm = LLMClient()
    instruction = "Group these takes about $" + ticker + ":\n\n" + "\n---\n".join(takes[:200])
    result = llm.call(
        purpose="narrative_take_clustering",
        system_prompt=SYSTEM,
        cached_static_context="",
        dynamic_context="",
        instruction=instruction,
        max_tokens=1024,
        ticker=ticker,
    )
    return {"ticker": ticker, "raw": result["text"]}
