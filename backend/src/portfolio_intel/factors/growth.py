"""Growth sub-factors. All directions: higher is better."""

from __future__ import annotations

from typing import Any


def compute(fundamentals: dict[str, Any]) -> dict[str, float | None]:
    return {
        "revenue_growth_ttm": _to_float(fundamentals.get("revenue_growth")),
        "revenue_cagr_3yr": fundamentals.get("revenue_cagr_3yr"),
        "eps_growth_ttm": _to_float(fundamentals.get("earnings_growth")),
        "fcf_growth_ttm": fundamentals.get("fcf_growth_ttm"),
    }


def _to_float(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
