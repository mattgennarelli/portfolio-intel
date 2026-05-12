"""Group events into per-ticker per-day clusters for alerting."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any


def group_events_by_ticker_and_date(events: list[dict[str, Any]]) -> dict[tuple[str, date], list[dict[str, Any]]]:
    out: dict[tuple[str, date], list[dict[str, Any]]] = defaultdict(list)
    for ev in events:
        d = ev["occurred_at"].date() if isinstance(ev.get("occurred_at"), datetime) else ev.get("occurred_at")
        out[(ev["ticker"], d)].append(ev)
    return out
