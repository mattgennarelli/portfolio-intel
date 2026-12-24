"""Bucket assignment from composite z-score, with held-vs-not adjustment for ADD/TRIM."""

from __future__ import annotations

from typing import Any

from ..constants import CONFIDENCE_LOW_HIGH


DRIFT_OVERWEIGHT_PP = 5.0
DRIFT_UNDERWEIGHT_PP = -1.0

# Ratings that must never be put forward as something to buy.
NO_BUY_RATINGS: frozenset[str] = frozenset({"AVOID", "SELL", "STRONG_SELL"})


def bucket_for_zscore(z: float | None, *, held: bool, drift_pp: float | None = None) -> str:
    """Assign a recommendation bucket from a composite z-score and position state.

    Args:
        z: composite z-score
        held: whether the user holds the position
        drift_pp: per-account drift (current_weight_pct - target_weight_pct), positive = overweight.
            Target weights are computed (see ADR 011), so drift moves with conviction —
            a winner whose z rises sees its target rise and drift stays small.
    """
    if z is None:
        return "WATCH"

    if not held:
        if z > 1.5:
            return "STRONG_BUY"
        if z > 0.75:
            return "BUY"
        if z > -0.25:
            return "HOLD"
        return "AVOID"

    if z > 1.5:
        return "STRONG_BUY"
    if z > 0.75:
        return "BUY"
    if z > 0.25:
        if drift_pp is not None and drift_pp < DRIFT_UNDERWEIGHT_PP:
            return "ADD"
        return "HOLD"
    if z > -0.25:
        if drift_pp is not None and drift_pp > DRIFT_OVERWEIGHT_PP:
            return "TRIM"
        return "HOLD"
    if z > -0.75:
        if drift_pp is not None and drift_pp < 0:
            return "HOLD"
        return "TRIM"
    if z > -1.5:
        return "SELL"
    return "STRONG_SELL"


def confidence_from_factors(score: dict[str, Any]) -> float:
    """Crude confidence: magnitude of composite + agreement across non-null group scores."""
    composite = score.get("composite_zscore") or 0.0
    magnitude = min(abs(composite) / 2.0, 1.0)
    groups = [
        score.get(k)
        for k in ("value_score", "quality_score", "growth_score", "momentum_score", "sentiment_score", "technical_score")
        if score.get(k) is not None
    ]
    if not groups:
        return 0.0
    if composite >= 0:
        agreement = sum(1 for g in groups if g >= 0) / len(groups)
    else:
        agreement = sum(1 for g in groups if g <= 0) / len(groups)
    return round(0.5 * magnitude + 0.5 * agreement, 3)


def confidence_label(confidence: float | None) -> str:
    if confidence is None:
        return "unknown"
    low, high = CONFIDENCE_LOW_HIGH
    if confidence < low:
        return "low"
    if confidence < high:
        return "medium"
    return "high"
