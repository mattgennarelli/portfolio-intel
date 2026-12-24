"""Repository for `events` and `event_clusters` tables."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg.types.json import Json

from ..client import get_db


def _json_nan_safe(obj: Any) -> Any:
    """Recursively replace non-finite floats (NaN/Inf) with None.

    Postgres rejects the JSON tokens `NaN`/`Infinity` on insert into a JSONB column,
    but Python's `json` module (which psycopg's `Json` wrapper uses) happily emits
    them by default. Detector-level guards should already keep NaN out of
    `raw_data`, but this is a safety net at the persistence boundary so a future
    detector bug degrades to a null field instead of a hard insert failure that
    drops the whole event (and, upstream, the whole ticker's event-detection pass).
    """
    if isinstance(obj, dict):
        return {k: _json_nan_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_nan_safe(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def insert_event(
    *,
    ticker: str,
    event_type: str,
    occurred_at: datetime,
    source: str,
    source_url: str | None = None,
    materiality_score: float | None = None,
    raw_data: dict[str, Any] | None = None,
    cluster_id: UUID | None = None,
) -> str:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
                INSERT INTO events (ticker, event_type, occurred_at, source, source_url,
                                    materiality_score, raw_data, cluster_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
            (
                ticker,
                event_type,
                occurred_at,
                source,
                source_url,
                materiality_score,
                Json(_json_nan_safe(raw_data)) if raw_data else None,
                str(cluster_id) if cluster_id else None,
            ),
        )
        return str(cur.fetchone()["id"])


def get_or_create_cluster(ticker: str, cluster_date: date, primary_event_type: str | None = None) -> str:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM event_clusters WHERE ticker = %s AND cluster_date = %s",
            (ticker, cluster_date),
        )
        row = cur.fetchone()
        if row:
            return str(row["id"])
        cur.execute(
            """
                INSERT INTO event_clusters (ticker, cluster_date, primary_event_type, event_count)
                VALUES (%s, %s, %s, 0)
                RETURNING id
                """,
            (ticker, cluster_date, primary_event_type),
        )
        return str(cur.fetchone()["id"])


def increment_cluster_count(cluster_id: UUID) -> None:
    with get_db() as conn:
        conn.execute(
            "UPDATE event_clusters SET event_count = event_count + 1 WHERE id = %s",
            (str(cluster_id),),
        )


def update_cluster_driver(cluster_id: UUID, likely_driver: str) -> None:
    with get_db() as conn:
        conn.execute(
            "UPDATE event_clusters SET likely_driver = %s WHERE id = %s",
            (likely_driver, str(cluster_id)),
        )


def list_recent_events(ticker: str, since: datetime | None = None) -> list[dict[str, Any]]:
    since = since or (datetime.now() - timedelta(days=90))
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
                SELECT * FROM events
                WHERE ticker = %s AND occurred_at >= %s
                ORDER BY occurred_at DESC
                """,
            (ticker, since),
        )
        return cur.fetchall()


def list_clusters_for_date(d: date) -> list[dict[str, Any]]:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
                SELECT c.*, COUNT(e.id) AS counted
                FROM event_clusters c
                LEFT JOIN events e ON e.cluster_id = c.id
                WHERE c.cluster_date = %s
                GROUP BY c.id
                ORDER BY counted DESC
                """,
            (d,),
        )
        return cur.fetchall()
