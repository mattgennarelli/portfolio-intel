"""Date helpers — trading day arithmetic, ISO formatting, market windows."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
UTC = timezone.utc


def utcnow() -> datetime:
    return datetime.now(UTC)


def today_et() -> date:
    return datetime.now(ET).date()


def to_iso(d: date | datetime) -> str:
    return d.isoformat()


def is_weekday(d: date) -> bool:
    return d.weekday() < 5


def previous_trading_day(d: date) -> date:
    """Naive: previous weekday. Does not account for US holidays."""
    cursor = d - timedelta(days=1)
    while not is_weekday(cursor):
        cursor -= timedelta(days=1)
    return cursor


def trading_days_back(d: date, n: int) -> date:
    """Return the trading day n weekdays before d. Naive holiday handling."""
    cursor = d
    remaining = n
    while remaining > 0:
        cursor -= timedelta(days=1)
        if is_weekday(cursor):
            remaining -= 1
    return cursor


def market_is_open(now: datetime | None = None) -> bool:
    """Naive US equity regular-hours check (9:30am-4pm ET, Mon-Fri). No holidays."""
    now = now or datetime.now(ET)
    if not is_weekday(now.date()):
        return False
    open_t = now.replace(hour=9, minute=30, second=0, microsecond=0)
    close_t = now.replace(hour=16, minute=0, second=0, microsecond=0)
    return open_t <= now <= close_t
