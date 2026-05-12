"""Dedup logic: one alert per (user, ticker, day) and 3-day suppression unless event-type set changes."""

from __future__ import annotations

from datetime import date
from typing import Iterable
from uuid import UUID

from ..constants import ALERT_SUPPRESSION_DAYS
from ..db.repositories import alerts as alert_repo


def should_send(
    *,
    user_id: UUID,
    ticker: str,
    today: date,
    new_event_types: set[str],
    has_recommendation_change: bool,
) -> bool:
    """Return True if the alert is novel enough to send.

    Rules:
      - Recommendation changes always send (highest signal)
      - Otherwise, suppress if a same-day alert already exists
      - Otherwise, suppress if same-ticker alerts in the last N days have the same event-type set
    """
    if has_recommendation_change:
        return True
    if alert_repo.already_sent_today(user_id, ticker, today):
        return False
    recent_types = alert_repo.get_recent_event_types(user_id, ticker, days=ALERT_SUPPRESSION_DAYS)
    novel_types = new_event_types - recent_types
    return bool(novel_types)
