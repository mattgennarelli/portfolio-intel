"""Repository for `alerts_sent`."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg.types.json import Json

from ..client import get_db


def already_sent_today(user_id: UUID, ticker: str, on_date: date) -> bool:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM alerts_sent
                WHERE user_id = %s AND ticker = %s AND alert_date = %s
                LIMIT 1
                """,
                (str(user_id), ticker, on_date),
            )
            return cur.fetchone() is not None


def get_recent_event_types(user_id: UUID, ticker: str, days: int = 3) -> set[str]:
    """Return the set of event types alerted for this ticker in the last N days.

    Used to suppress repeat alerts unless the underlying event type set changes.
    """
    since = datetime.now() - timedelta(days=days)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT e.event_type
                FROM alerts_sent a
                JOIN event_clusters c ON c.id = a.cluster_id
                JOIN events e ON e.cluster_id = c.id
                WHERE a.user_id = %s AND a.ticker = %s AND a.sent_at >= %s
                """,
                (str(user_id), ticker, since),
            )
            return {row["event_type"] for row in cur.fetchall()}


def insert_alert(
    *,
    user_id: UUID,
    ticker: str,
    alert_date: date,
    cluster_id: UUID | None,
    severity: str,
    channel: str,
    message: str,
    account_id: UUID | None = None,
) -> str | None:
    """Insert and return id, or None if a same-day alert already exists (unique violation)."""
    with get_db() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO alerts_sent (user_id, account_id, ticker, alert_date,
                                             cluster_id, severity, channel, message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        str(user_id),
                        str(account_id) if account_id else None,
                        ticker,
                        alert_date,
                        str(cluster_id) if cluster_id else None,
                        severity,
                        channel,
                        message,
                    ),
                )
                return str(cur.fetchone()["id"])
            except Exception:
                conn.rollback()
                return None


def mark_delivered(alert_id: UUID, response: dict[str, Any]) -> None:
    with get_db() as conn:
        conn.execute(
            """
            UPDATE alerts_sent
            SET delivered = TRUE, delivery_attempted_at = now(), delivery_response = %s
            WHERE id = %s
            """,
            (Json(response), str(alert_id)),
        )


def list_recent(user_id: UUID, since_days: int = 30) -> list[dict[str, Any]]:
    since = (datetime.now() - timedelta(days=since_days)).date()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM alerts_sent
                WHERE user_id = %s AND alert_date >= %s
                ORDER BY sent_at DESC
                """,
                (str(user_id), since),
            )
            return cur.fetchall()
