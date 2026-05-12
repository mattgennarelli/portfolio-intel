"""Helpers for explicit alert suppression (e.g., user-initiated mute)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from ..db.repositories import user_profiles as profile_repo


def is_ticker_muted(user_id: UUID, ticker: str) -> bool:
    profile = profile_repo.get_profile(user_id) or {}
    prefs = profile.get("alert_preferences") or {}
    muted = prefs.get("muted_tickers", []) if isinstance(prefs, dict) else []
    return ticker in muted
