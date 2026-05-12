"""Watchlist endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from ...anomaly.promote import demote_to_dismissed, promote_to_tier_2
from ...db.client import get_db
from ..deps import CurrentUserId

router = APIRouter()


class WatchlistAdd(BaseModel):
    account_id: UUID
    ticker: str
    reason: str | None = None


@router.get("")
def list_watchlist(user_id: CurrentUserId) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.*, ti.name, ti.sector, ti.industry, ti.market_cap_value
                FROM ticker_tiers t
                LEFT JOIN tickers ti ON ti.ticker = t.ticker
                WHERE t.user_id = %s AND t.tier = 'watchlist'
                ORDER BY t.promoted_at DESC
                """,
                (str(user_id),),
            )
            return cur.fetchall()


@router.post("")
def add_to_watchlist(payload: WatchlistAdd, user_id: CurrentUserId) -> dict[str, Any]:
    promote_to_tier_2(
        user_id=user_id,
        account_id=payload.account_id,
        ticker=payload.ticker.upper(),
        reason=payload.reason or "user_added",
    )
    return {"status": "ok"}


@router.delete("/{ticker}")
def remove_from_watchlist(
    ticker: str,
    account_id: UUID,
    user_id: CurrentUserId,
) -> dict[str, Any]:
    demote_to_dismissed(user_id=user_id, account_id=account_id, ticker=ticker.upper())
    return {"status": "dismissed"}
