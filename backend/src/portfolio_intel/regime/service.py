"""Pull price history from the DB and assemble a RegimeSnapshot.

Thin glue between ``db.repositories.prices`` and the deterministic signals in
``regime.signals``. Kept separate so the signal logic can be unit-tested with
synthetic series and no DB.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from .signals import (
    BROAD_MARKET_TICKER,
    SECTOR_ETFS,
    RegimeSnapshot,
    compute_regime_snapshot,
    default_regime_snapshot,
)


_HISTORY_WINDOW_DAYS = 400  # ~ 1.5y, comfortably above the 252d vol window


def _fetch_history(ticker: str, since: date):
    """Lazy import — keeps the signals module DB-free for unit tests."""
    from ..db.repositories import prices as price_repo
    try:
        return price_repo.get_history(ticker, since=since)
    except Exception:  # pragma: no cover - propagated as missing history
        return None


def build_regime_snapshot(as_of: date | None = None) -> RegimeSnapshot:
    """Read recent prices for SPY + sector ETFs and assemble a regime snapshot.

    Returns a default neutral snapshot if no SPY history is available — never
    raises. Downstream layers should treat the snapshot as authoritative for the
    request.
    """
    today = as_of or date.today()
    since = today - timedelta(days=_HISTORY_WINDOW_DAYS)
    broad = _fetch_history(BROAD_MARKET_TICKER, since)
    if broad is None or (hasattr(broad, "empty") and broad.empty):
        return default_regime_snapshot(today)
    sectors = {tk: _fetch_history(tk, since) for tk in SECTOR_ETFS}
    return compute_regime_snapshot(
        broad_history=broad,
        sector_histories=sectors,
        as_of=today,
    )


@lru_cache(maxsize=1)
def _cached_today() -> tuple[date, RegimeSnapshot]:
    """Cache key intentionally just the date — recomputes once per UTC day."""
    today = date.today()
    return today, build_regime_snapshot(today)


def get_regime_snapshot(*, force_refresh: bool = False) -> RegimeSnapshot:
    """Memoized accessor for the current-day regime snapshot.

    Use this from request paths so each request doesn't re-hit prices_daily for
    the same regime. Tests / jobs should call ``build_regime_snapshot`` directly.
    """
    if force_refresh:
        _cached_today.cache_clear()
    cached_date, snap = _cached_today()
    if cached_date != date.today():
        _cached_today.cache_clear()
        return _cached_today()[1]
    return snap
