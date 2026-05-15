"""Model routing decisions per task purpose.

See docs/prompt-engineering.md and docs/cost-optimization.md.
"""

from __future__ import annotations

from ..config import get_settings


def model_for(purpose: str) -> str:
    s = get_settings()
    if purpose in {
        "news_classification",
        "event_materiality",
        "narrative_take_clustering",
        "theme_classification",
    }:
        return s.anthropic_model_haiku
    if purpose in {"tier1_event_triggered_thesis", "weekly_digest", "deep_disagreement_review"}:
        return s.anthropic_model_opus
    # default: tier1_nightly, tier2_promotion_thesis, dashboard_chat
    return s.anthropic_model_sonnet


def use_batch_for(purpose: str) -> bool:
    return purpose in {"tier1_nightly_thesis", "shadow_backfill_explanations"}
