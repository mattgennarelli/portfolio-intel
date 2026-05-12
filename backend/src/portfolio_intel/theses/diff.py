"""Diff helpers for prior vs new thesis surfaces."""

from __future__ import annotations

from typing import Any


def diff_summary(prior: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    if not prior:
        return {"is_first": True}
    return {
        "is_first": False,
        "recommendation_changed": prior.get("recommendation") != new.get("recommendation"),
        "from_recommendation": prior.get("recommendation"),
        "to_recommendation": new.get("recommendation"),
        "headline_changed": prior.get("headline") != new.get("headline"),
        "break_conditions_changed": prior.get("thesis_break_conditions") != new.get("thesis_break_conditions"),
    }
