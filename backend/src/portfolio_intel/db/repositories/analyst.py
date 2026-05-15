"""Repository for `analyst_snapshots` table."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..client import get_db


def upsert_snapshot(ticker: str, snapshot_date: date, data: dict[str, Any]) -> None:
    """Insert today's analyst snapshot; overwrite if rerun same day."""
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO analyst_snapshots (
              ticker, snapshot_date,
              target_mean_price, target_high_price, target_low_price, target_median_price,
              recommendation_mean, num_analyst_opinions,
              forward_eps, trailing_eps, forward_pe
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (ticker, snapshot_date) DO UPDATE SET
              target_mean_price    = EXCLUDED.target_mean_price,
              target_high_price    = EXCLUDED.target_high_price,
              target_low_price     = EXCLUDED.target_low_price,
              target_median_price  = EXCLUDED.target_median_price,
              recommendation_mean  = EXCLUDED.recommendation_mean,
              num_analyst_opinions = EXCLUDED.num_analyst_opinions,
              forward_eps          = EXCLUDED.forward_eps,
              trailing_eps         = EXCLUDED.trailing_eps,
              forward_pe           = EXCLUDED.forward_pe,
              fetched_at           = now()
            """,
            (
                ticker, snapshot_date,
                data.get("target_mean_price"), data.get("target_high_price"),
                data.get("target_low_price"), data.get("target_median_price"),
                data.get("recommendation_mean"), data.get("num_analyst_opinions"),
                data.get("forward_eps"), data.get("trailing_eps"), data.get("forward_pe"),
            ),
        )


def get_latest(ticker: str) -> dict[str, Any] | None:
    """Return the most recent snapshot for a ticker, or None."""
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM analyst_snapshots WHERE ticker = %s "
            "ORDER BY snapshot_date DESC LIMIT 1",
            (ticker,),
        )
        return cur.fetchone()


def get_on_or_before(ticker: str, on: date) -> dict[str, Any] | None:
    """Return the snapshot at-or-before `on` (used for 90d-ago lookups)."""
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM analyst_snapshots "
            "WHERE ticker = %s AND snapshot_date <= %s "
            "ORDER BY snapshot_date DESC LIMIT 1",
            (ticker, on),
        )
        return cur.fetchone()
