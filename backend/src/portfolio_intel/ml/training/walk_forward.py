"""Phase 2: walk-forward partitioning for time-series ML training."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Iterator


def walk_forward_splits(
    *,
    start: date,
    end: date,
    train_years: int = 3,
    test_months: int = 6,
) -> Iterator[tuple[date, date, date, date]]:
    """Yield (train_start, train_end, test_start, test_end) tuples covering [start, end]."""
    cursor = date(start.year + train_years, start.month, 1)
    while cursor < end:
        train_start = date(cursor.year - train_years, cursor.month, 1)
        train_end = cursor - timedelta(days=1)
        test_start = cursor
        next_month = cursor.month + test_months
        next_year = cursor.year + (next_month - 1) // 12
        test_end_month = ((next_month - 1) % 12) + 1
        test_end = date(next_year, test_end_month, 1) - timedelta(days=1)
        yield train_start, train_end, test_start, test_end
        cursor = date(next_year, test_end_month, 1)
