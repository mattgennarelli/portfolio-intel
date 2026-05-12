"""Public promotion helpers + auto-prune of expired Tier 2 entries."""

from __future__ import annotations

import logging
from uuid import UUID

from ..db.client import get_db
from .scan import promote as _promote

log = logging.getLogger(__name__)


def promote_to_tier_2(*, user_id: UUID, account_id: UUID, ticker: str, reason: str) -> bool:
    return _promote(user_id=user_id, account_id=account_id, ticker=ticker, reason=reason)


def demote_to_dismissed(*, user_id: UUID, account_id: UUID, ticker: str) -> None:
    with get_db() as conn:
        conn.execute(
            """
            UPDATE ticker_tiers SET tier='dismissed', expires_at=NULL
            WHERE user_id=%s AND account_id=%s AND ticker=%s AND tier='watchlist'
            """,
            (str(user_id), str(account_id), ticker),
        )


def prune_expired_watchlist() -> int:
    """Delete watchlist entries whose expires_at is past and which have no triggering events.

    Returns count of pruned rows.
    """
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM ticker_tiers
                WHERE tier='watchlist'
                  AND expires_at IS NOT NULL
                  AND expires_at < now()
                """,
            )
            return cur.rowcount or 0
