#!/usr/bin/env python3
"""Seed the transactions table from current positions state.

Idempotent — skips accounts that already have transactions. Reconstructs a
plausible cash-flow history:
  - one deposit equal to held_cost_basis − total_realized (so final cash = 0)
  - one synthetic buy per held position at its current cost_basis
  - one buy+sell round-trip for each position with realized_gain != 0
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import transactions as tx_repo


def backfill_account(account_id: str) -> None:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS n FROM transactions WHERE account_id = %s",
            (account_id,),
        )
        if cur.fetchone()["n"] > 0:
            print(f"  skip: {account_id} already has transactions")
            return

        cur.execute(
            """
            SELECT ticker, shares, cost_basis, realized_gain
            FROM positions WHERE account_id = %s
            """,
            (account_id,),
        )
        rows = cur.fetchall()

    held_cost = Decimal(0)
    total_realized = Decimal(0)
    for r in rows:
        shares = Decimal(r["shares"] or 0)
        cb = Decimal(r["cost_basis"]) if r["cost_basis"] is not None else None
        rg = Decimal(r["realized_gain"] or 0)
        if shares > 0 and cb is not None:
            held_cost += shares * cb
        total_realized += rg

    deposit_amount = held_cost - total_realized
    print(
        f"  account {account_id}: deposit ${deposit_amount} "
        f"(held_cost ${held_cost}, realized ${total_realized})"
    )

    uid = UUID(account_id)
    tx_repo.insert(
        account_id=uid,
        type="deposit",
        amount=deposit_amount,
        notes="seed: initial deposit",
    )

    for r in rows:
        ticker = r["ticker"]
        shares = Decimal(r["shares"] or 0)
        cb = Decimal(r["cost_basis"]) if r["cost_basis"] is not None else None
        rg = Decimal(r["realized_gain"] or 0)

        if shares > 0 and cb is not None:
            cost = shares * cb
            tx_repo.insert(
                account_id=uid,
                type="buy",
                ticker=ticker,
                shares=shares,
                price=cb,
                amount=-cost,
                notes="seed: initial buy",
            )

        if rg != 0 and cb is not None:
            buy_price = cb
            sell_price = cb + rg
            tx_repo.insert(
                account_id=uid,
                type="buy",
                ticker=ticker,
                shares=Decimal(1),
                price=buy_price,
                amount=-buy_price,
                notes="seed: synthetic round-trip (buy)",
            )
            tx_repo.insert(
                account_id=uid,
                type="sell",
                ticker=ticker,
                shares=Decimal(1),
                price=sell_price,
                amount=sell_price,
                realized_gain=rg,
                notes="seed: synthetic round-trip (sell)",
            )


def main() -> None:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT DISTINCT account_id FROM positions")
        accounts = [str(r["account_id"]) for r in cur.fetchall()]
    print(f"found {len(accounts)} account(s)")
    for acc in accounts:
        backfill_account(acc)


if __name__ == "__main__":
    main()
