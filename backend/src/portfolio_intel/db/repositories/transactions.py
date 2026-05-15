"""Transactions repository.

Every cash flow goes through here. Position state and realized_gain are kept
as a maintained projection by `apply_transaction`, which is the single
write-path. Cash balance and total deposits are derived from SUM(amount).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from ..client import get_db

TxType = Literal["deposit", "withdraw", "buy", "sell"]


def insert(
    *,
    account_id: UUID,
    type: TxType,
    ticker: str | None = None,
    shares: Decimal | None = None,
    price: Decimal | None = None,
    amount: Decimal,
    realized_gain: Decimal | None = None,
    occurred_at: datetime | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO transactions
              (account_id, type, ticker, shares, price, amount, realized_gain, occurred_at, notes)
            VALUES
              (%s, %s, %s, %s, %s, %s, %s, COALESCE(%s, now()), %s)
            RETURNING id, account_id, type, ticker, shares, price, amount,
                      realized_gain, occurred_at, notes
            """,
            (
                str(account_id), type, ticker, shares, price, amount,
                realized_gain, occurred_at, notes,
            ),
        )
        return cur.fetchone()


def list_for_account(account_id: UUID, limit: int = 500) -> list[dict[str, Any]]:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, type, ticker, shares, price, amount, realized_gain,
                   occurred_at, notes
            FROM transactions
            WHERE account_id = %s
            ORDER BY occurred_at DESC, created_at DESC
            LIMIT %s
            """,
            (str(account_id), limit),
        )
        return cur.fetchall()


def cash_balance(account_id: UUID) -> Decimal:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS cash FROM transactions WHERE account_id = %s",
            (str(account_id),),
        )
        row = cur.fetchone()
        return Decimal(row["cash"])


def total_deposits(account_id: UUID) -> Decimal:
    """Net deposits = SUM(deposit) − SUM(withdraw)."""
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS net
            FROM transactions
            WHERE account_id = %s AND type IN ('deposit','withdraw')
            """,
            (str(account_id),),
        )
        row = cur.fetchone()
        return Decimal(row["net"])
