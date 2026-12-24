"""Top-level thesis generation: build context, call LLM, validate, persist."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from ..db.repositories import factor_scores as score_repo
from ..db.repositories import theses as thesis_repo
from ..llm.client import LLMClient
from ..llm.routing import model_for
from ..portfolio.snapshot import held_ratings
from .context import build as build_context
from .schema import Thesis

log = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).parent / "prompts"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text()


_TEMPLATES = {
    "tier1_nightly_thesis": "tier1_deep.md",
    "tier1_event_triggered_thesis": "event_triggered.md",
    "tier2_promotion_thesis": "tier2_standard.md",
    "weekly_digest": "weekly_digest.md",
}


def load_template(purpose: str) -> str:
    return _load_prompt(_TEMPLATES.get(purpose, "tier1_deep.md"))


def generate_thesis(
    *,
    user_id: UUID,
    account_id: UUID,
    ticker: str,
    purpose: str = "tier1_nightly_thesis",
    trigger_reason: str | None = None,
    trigger_event_id: UUID | None = None,
    llm: LLMClient | None = None,
) -> dict[str, Any]:
    """Generate, validate, and persist a thesis. Returns the persisted thesis dict."""
    llm = llm or LLMClient()
    score = score_repo.get_latest_score(ticker)
    if not score:
        raise RuntimeError(f"No factor score for {ticker} — run scoring before thesis generation")

    system_prompt = _load_prompt("system_prompt.md")
    extra_instruction = load_template(purpose)

    ctx = build_context(
        user_id=user_id, account_id=account_id, ticker=ticker, purpose=purpose, trigger_reason=trigger_reason
    )
    instruction = ctx["instruction"] + "\n\n" + extra_instruction

    # The stored rating ignores ownership; the model is given the holder's.
    rating = held_ratings(user_id).get(ticker) or score.get("recommendation")
    ctx["dynamic"] = with_rating(ctx["dynamic"], rating)

    _, parsed = _call_with_retry(
        llm,
        purpose=purpose,
        system_prompt=system_prompt,
        cached_static=ctx["cached_static"],
        dynamic=ctx["dynamic"],
        instruction=instruction,
        ticker=ticker,
    )

    confidence = float(score.get("confidence") or 0.0)
    persisted = {
        "user_id": user_id,
        "account_id": account_id,
        "ticker": ticker,
        "model_used": model_for(purpose),
        "factor_model_version": score.get("model_version"),
        "trigger_event_id": trigger_event_id,
        "trigger_reason": trigger_reason,
        "recommendation": rating,
        "confidence": confidence,
        "factor_scores": {
            k: float(score[k]) if score.get(k) is not None else None
            for k in (
                "value_score",
                "quality_score",
                "growth_score",
                "momentum_score",
                "sentiment_score",
                "technical_score",
                "composite_zscore",
            )
        },
        "headline": parsed.headline,
        "bull_case": parsed.bull_case,
        "bear_case": parsed.bear_case,
        "narrative": parsed.narrative,
        "thesis_break_conditions": parsed.thesis_break_conditions,
        "what_changed_since_last": parsed.what_changed_since_last,
        "llm_disagreement": parsed.llm_disagreement,
        "key_metrics": parsed.key_metrics,
        "citations": [c.model_dump() for c in parsed.citations],
        "status": "current",
    }

    persisted["id"] = thesis_repo.insert_thesis(persisted)
    return persisted


def with_rating(dynamic: str, rating: str | None) -> str:
    """Replace the rating in the dynamic context block, keeping its format."""
    data = json.loads(dynamic)
    data["factor_scores"]["recommendation_from_factor_engine"] = rating
    return json.dumps(data, indent=2, default=str)


def _call_with_retry(
    llm: LLMClient,
    *,
    purpose: str,
    system_prompt: str,
    cached_static: str,
    dynamic: str,
    instruction: str,
    ticker: str,
    max_attempts: int = 3,
) -> tuple[str, Thesis]:
    last_error: str | None = None
    for attempt in range(1, max_attempts + 1):
        full_instruction = instruction
        if last_error:
            full_instruction += (
                f"\n\nYour prior response failed validation with error:\n{last_error}\n"
                "Re-emit valid JSON conforming exactly to the schema."
            )
        result = llm.call(
            purpose=purpose,
            system_prompt=system_prompt,
            cached_static_context=cached_static,
            dynamic_context=dynamic,
            instruction=full_instruction,
            ticker=ticker,
            metadata={"attempt": attempt},
        )
        text = result["text"].strip()
        try:
            payload = _extract_json(text)
            parsed = Thesis.model_validate(payload)
            return text, parsed
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)
            log.warning("thesis validation failed (attempt %d/%d): %s", attempt, max_attempts, exc)
    raise RuntimeError(f"thesis generation failed after {max_attempts} attempts; last error: {last_error}")


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise json.JSONDecodeError("no JSON object found", text, 0)
    return json.loads(text[start : end + 1])
