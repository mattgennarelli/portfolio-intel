from __future__ import annotations

from datetime import date

from portfolio_intel.utils.dates import is_weekday, previous_trading_day, trading_days_back


def test_is_weekday_detects_weekend():
    assert is_weekday(date(2026, 5, 11)) is True  # Monday
    assert is_weekday(date(2026, 5, 16)) is False  # Saturday


def test_previous_trading_day_skips_weekend():
    monday = date(2026, 5, 11)
    assert previous_trading_day(monday) == date(2026, 5, 8)


def test_trading_days_back_5():
    monday = date(2026, 5, 11)
    assert trading_days_back(monday, 5) == date(2026, 5, 4)
