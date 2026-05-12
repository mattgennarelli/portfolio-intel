"""Aggregate factor exposure across a portfolio."""

from __future__ import annotations

from typing import Any

from ..db.repositories import factor_scores as score_repo


def portfolio_factor_exposure(holdings: list[dict[str, Any]]) -> dict[str, Any]:
    """Weighted average factor scores across a portfolio."""
    total_weight = sum(float(h.get("market_value", 0)) for h in holdings)
    if total_weight <= 0:
        return {}
    sums: dict[str, float] = {k: 0.0 for k in (
        "value_score", "quality_score", "growth_score",
        "momentum_score", "sentiment_score", "technical_score",
    )}
    counted = {k: 0.0 for k in sums}
    for h in holdings:
        score = score_repo.get_latest_score(h["ticker"])
        if not score:
            continue
        weight = float(h.get("market_value", 0)) / total_weight
        for k in sums:
            v = score.get(k)
            if v is None:
                continue
            sums[k] += float(v) * weight
            counted[k] += weight
    return {k: (sums[k] / counted[k]) if counted[k] > 0 else None for k in sums}
