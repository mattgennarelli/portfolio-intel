"""Value sub-factors. Direction notes:
  - pe, ps, pb, ev_ebitda: lower is better → values are negated downstream during normalization
  - fcf_yield: higher is better
"""

from __future__ import annotations

from typing import Any

from ..utils.math import safe_div


def compute(fundamentals: dict[str, Any]) -> dict[str, float | None]:
    pe = fundamentals.get("pe_ttm")
    ps = fundamentals.get("ps_ttm")
    pb = fundamentals.get("pb")
    ev_ebitda = fundamentals.get("ev_ebitda")
    fcf = fundamentals.get("fcf")
    market_cap = fundamentals.get("market_cap")
    fcf_yield = safe_div(fcf, market_cap)
    return {
        "pe_ttm": _none_if_nonpositive(pe),
        "ps_ttm": _none_if_nonpositive(ps),
        "pb": _none_if_nonpositive(pb),
        "ev_ebitda": _none_if_nonpositive(ev_ebitda),
        "fcf_yield": fcf_yield,
    }


def _none_if_nonpositive(value):
    """Negative or zero P/E etc. is meaningless — drop to None for cleaner z-scoring.

    yfinance sometimes returns float('inf') for ratios with near-zero denominators
    (negative-earnings P/E, etc.). After JSON round-trip these surface as the string
    'Infinity', so coerce to None alongside non-finite floats.
    """
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    import math
    if not math.isfinite(f) or f <= 0:
        return None
    return f
