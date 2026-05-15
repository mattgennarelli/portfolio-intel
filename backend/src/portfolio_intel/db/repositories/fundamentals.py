"""Repository for `fundamentals` table."""

from __future__ import annotations

from typing import Any

from ..client import get_db


def get_latest(ticker: str) -> dict[str, Any] | None:
    """Return the most recent fundamentals snapshot's JSONB `data` payload, or None.

    Payload shape matches YFinanceClient.get_fundamentals() output.
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT data FROM fundamentals WHERE ticker = %s "
            "ORDER BY reported_at DESC NULLS LAST LIMIT 1",
            (ticker,),
        )
        row = cur.fetchone()
    if not row:
        return None
    return row["data"]
