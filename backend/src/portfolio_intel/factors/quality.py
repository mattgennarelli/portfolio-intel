"""Quality sub-factors. Direction:
  - roe, roa, gross_margin, gross_margin_trend_3yr, interest_coverage: higher is better
  - debt_to_equity: lower is better
"""

from __future__ import annotations

from typing import Any


def compute(fundamentals: dict[str, Any]) -> dict[str, float | None]:
    return {
        "roe": _to_float(fundamentals.get("roe")),
        "roa": _to_float(fundamentals.get("roa")),
        "gross_margin": _to_float(fundamentals.get("gross_margin")),
        "gross_margin_trend_3yr": fundamentals.get("gross_margin_trend_3yr"),
        "debt_to_equity": _to_float(fundamentals.get("debt_to_equity")),
        "interest_coverage": fundamentals.get("interest_coverage"),
    }


def _to_float(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
