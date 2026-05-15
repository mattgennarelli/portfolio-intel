"""Sentiment sub-factors: analyst PT change, forward-EPS revision, short interest trend.

Inputs come from local `analyst_snapshots` history (populated daily by the
yfinance snapshot job) instead of Finnhub paid endpoints. 90d deltas only
materialize once the table has ≥90 days of history; until then the relevant
sub-factors return None and are dropped during normalization.
"""

from __future__ import annotations

from typing import Any


def compute(
    fundamentals: dict[str, Any],
    snapshot_today: dict[str, Any] | None,
    snapshot_90d_ago: dict[str, Any] | None,
) -> dict[str, float | None]:
    return {
        "analyst_eps_revision_90d": _eps_revision_90d(snapshot_today, snapshot_90d_ago),
        "pt_change_90d": _pt_change_90d(snapshot_today, snapshot_90d_ago),
        "short_interest_trend": _short_interest_trend(fundamentals),
    }


def _pct_change(current: Any, prior: Any) -> float | None:
    if current is None or prior in (None, 0):
        return None
    try:
        return float(current) / float(prior) - 1.0
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _eps_revision_90d(
    today: dict[str, Any] | None, prior: dict[str, Any] | None
) -> float | None:
    if not today or not prior:
        return None
    return _pct_change(today.get("forward_eps"), prior.get("forward_eps"))


def _pt_change_90d(
    today: dict[str, Any] | None, prior: dict[str, Any] | None
) -> float | None:
    if not today or not prior:
        return None
    return _pct_change(today.get("target_mean_price"), prior.get("target_mean_price"))


def _short_interest_trend(fundamentals: dict[str, Any]) -> float | None:
    """Proxy short interest trend with short ratio (days to cover)."""
    short_ratio = fundamentals.get("short_ratio")
    if short_ratio is None:
        return None
    try:
        return float(short_ratio)
    except (TypeError, ValueError):
        return None
