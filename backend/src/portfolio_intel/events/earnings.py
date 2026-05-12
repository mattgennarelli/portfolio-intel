"""Detect earnings releases — beats, misses, guidance changes.

Phase 1 uses Finnhub's earnings calendar; full transcript and guidance parsing is Phase 2 (FMP).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from ..data.finnhub_client import FinnhubClient

log = logging.getLogger(__name__)


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    fh = FinnhubClient()
    cal = fh.get_earnings_calendar(
        since=since.date(), until=(since + timedelta(days=120)).date()
    )
    relevant = [row for row in cal if row.get("symbol") == ticker]
    out: list[dict[str, Any]] = []
    for row in relevant:
        try:
            occurred = datetime.strptime(row.get("date", ""), "%Y-%m-%d")
        except ValueError:
            continue
        if occurred < since:
            continue
        actual = row.get("epsActual")
        estimate = row.get("epsEstimate")
        if actual is not None and estimate is not None:
            event_type = "earnings_beat" if actual > estimate else "earnings_miss" if actual < estimate else "earnings_release"
            materiality = 0.85
        else:
            event_type = "earnings_release"
            materiality = 0.5
        out.append(
            {
                "event_type": event_type,
                "occurred_at": occurred,
                "source": "finnhub",
                "source_url": None,
                "materiality_score": materiality,
                "raw_data": row,
            }
        )
    return out
