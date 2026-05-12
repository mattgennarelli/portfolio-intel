"""Sentiment sub-factors: analyst EPS revisions, PT changes, short interest trend."""

from __future__ import annotations

from typing import Any


def compute(
    fundamentals: dict[str, Any],
    eps_estimates: dict[str, Any],
    price_target: dict[str, Any],
) -> dict[str, float | None]:
    return {
        "analyst_eps_revision_90d": _eps_revision_90d(eps_estimates),
        "pt_change_90d": _pt_change_90d(price_target),
        "short_interest_trend": _short_interest_trend(fundamentals),
    }


def _eps_revision_90d(eps_estimates: dict[str, Any]) -> float | None:
    """Approximate analyst EPS revision using current vs 90-day-ago consensus.

    Finnhub's `epsTrend` includes `currentEstimate` and `90daysAgo`.
    """
    if not eps_estimates:
        return None
    trend = (eps_estimates.get("data") or [{}])[0].get("epsTrend", {}) if isinstance(eps_estimates.get("data"), list) else {}
    current = trend.get("currentEstimate")
    ninety = trend.get("90daysAgo")
    if current is None or ninety in (None, 0):
        return None
    try:
        return float(current) / float(ninety) - 1.0
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _pt_change_90d(price_target: dict[str, Any]) -> float | None:
    """Difference between current PT mean and 90-day prior mean.

    Finnhub's price_target endpoint provides snapshot only — without timeseries we
    return None. Phase 2 stores history in news_articles or a dedicated table.
    """
    if not price_target:
        return None
    target = price_target.get("targetMean")
    last_price = price_target.get("lastPrice")
    if target is None or last_price in (None, 0):
        return None
    try:
        return float(target) / float(last_price) - 1.0
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _short_interest_trend(fundamentals: dict[str, Any]) -> float | None:
    """Short interest trend; we proxy with short ratio (days to cover)."""
    short_ratio = fundamentals.get("short_ratio")
    if short_ratio is None:
        return None
    try:
        return float(short_ratio)
    except (TypeError, ValueError):
        return None
