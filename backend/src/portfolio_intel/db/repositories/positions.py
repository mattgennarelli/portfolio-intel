"""Repository for `positions` table."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from ..client import get_db


def list_for_user(user_id: UUID) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT p.*, a.name AS account_name, a.account_type
                FROM positions p
                JOIN accounts a ON a.id = p.account_id
                WHERE a.user_id = %s
                ORDER BY p.ticker
                """,
                (str(user_id),),
            )
            return cur.fetchall()


def list_for_account(account_id: UUID) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM positions WHERE account_id = %s ORDER BY ticker",
                (str(account_id),),
            )
            return cur.fetchall()


def upsert_position(
    *,
    account_id: UUID,
    ticker: str,
    shares: Decimal,
    cost_basis: Decimal | None = None,
    acquired_at: date | None = None,
    target_weight_pct: Decimal | None = None,
    notes: str | None = None,
) -> None:
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO positions (account_id, ticker, shares, cost_basis, acquired_at,
                                   target_weight_pct, notes, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (account_id, ticker) DO UPDATE SET
              shares = EXCLUDED.shares,
              cost_basis = COALESCE(EXCLUDED.cost_basis, positions.cost_basis),
              acquired_at = COALESCE(EXCLUDED.acquired_at, positions.acquired_at),
              target_weight_pct = COALESCE(EXCLUDED.target_weight_pct, positions.target_weight_pct),
              notes = COALESCE(EXCLUDED.notes, positions.notes),
              updated_at = now()
            """,
            (str(account_id), ticker, shares, cost_basis, acquired_at, target_weight_pct, notes),
        )


def delete_position(position_id: UUID) -> None:
    with get_db() as conn:
        conn.execute("DELETE FROM positions WHERE id = %s", (str(position_id),))


def compute_account_drift(account_id: UUID) -> list[dict[str, Any]]:
    """Return per-position drift (current weight - target weight, in pp) for an account.

    Uses the most recent close from prices_daily.
    """
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH latest AS (
                    SELECT DISTINCT ON (ticker) ticker, close
                    FROM prices_daily
                    ORDER BY ticker, date DESC
                ),
                pos AS (
                    SELECT
                      p.id,
                      p.ticker,
                      p.shares,
                      p.target_weight_pct,
                      l.close,
                      (p.shares * l.close) AS market_value
                    FROM positions p
                    JOIN latest l ON l.ticker = p.ticker
                    WHERE p.account_id = %s
                ),
                tot AS (
                    SELECT SUM(market_value) AS total FROM pos
                )
                SELECT
                  pos.id,
                  pos.ticker,
                  pos.shares,
                  pos.target_weight_pct,
                  pos.close,
                  pos.market_value,
                  CASE WHEN tot.total > 0 THEN (pos.market_value / tot.total) * 100 ELSE 0 END AS current_weight_pct,
                  CASE
                    WHEN tot.total > 0 AND pos.target_weight_pct IS NOT NULL
                    THEN ((pos.market_value / tot.total) * 100) - pos.target_weight_pct
                    ELSE NULL
                  END AS drift_pp
                FROM pos, tot
                ORDER BY drift_pp DESC NULLS LAST
                """,
                (str(account_id),),
            )
            return cur.fetchall()
