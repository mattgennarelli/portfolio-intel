"""Events read endpoints — recent timeline, by ticker, cluster detail."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException

from ...db.client import get_db
from ...db.repositories import events as event_repo
from ..deps import CurrentUserId

router = APIRouter()


@router.get("")
def list_events(
    user_id: CurrentUserId,
    ticker: str | None = None,
    days: int = 30,
    limit: int = 100,
) -> list[dict[str, Any]]:
    since = datetime.utcnow() - timedelta(days=days)
    if ticker:
        return event_repo.list_recent_events(ticker.upper(), since=since)[:limit]
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.*
                FROM events e
                JOIN ticker_tiers t ON t.ticker = e.ticker AND t.user_id = %s
                  AND t.tier IN ('holding', 'watchlist')
                WHERE e.occurred_at >= %s
                ORDER BY e.occurred_at DESC
                LIMIT %s
                """,
                (str(user_id), since, limit),
            )
            return cur.fetchall()


@router.get("/{event_id}")
def get_event(event_id: UUID, user_id: CurrentUserId) -> dict[str, Any]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM events WHERE id = %s", (str(event_id),))
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="not found")
    return row


@router.get("/clusters/{cluster_id}")
def cluster(cluster_id: UUID, user_id: CurrentUserId) -> dict[str, Any]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM event_clusters WHERE id = %s", (str(cluster_id),))
            cluster_row = cur.fetchone()
            cur.execute(
                "SELECT * FROM events WHERE cluster_id = %s ORDER BY occurred_at",
                (str(cluster_id),),
            )
            events_rows = cur.fetchall()
    if not cluster_row:
        raise HTTPException(status_code=404, detail="cluster not found")
    return {"cluster": cluster_row, "events": events_rows}
