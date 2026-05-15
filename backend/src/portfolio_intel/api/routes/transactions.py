"""Transactions endpoints.

Every cash flow (deposit/withdraw/buy/sell) is created here. Buy and sell also
update the positions projection in the same request so reads stay consistent.
"""

from __future__ import annotations

import logging
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...db.client import get_db
from ...db.repositories import positions as position_repo
from ...db.repositories import tickers as ticker_repo
from ...db.repositories import transactions as tx_repo
from ..deps import CurrentUserId

log = logging.getLogger(__name__)
router = APIRouter()


def _ensure_ticker(ticker: str) -> None:
    if ticker_repo.get_ticker(ticker) is not None:
        return
    import yfinance as yf

    try:
        info = yf.Ticker(ticker).info or {}
    except Exception as exc:  # noqa: BLE001
        log.warning("yfinance info fetch failed for %s: %s", ticker, exc)
        info = {}
    name = info.get("longName") or info.get("shortName")
    quote_type = info.get("quoteType")
    if not name and not quote_type:
        raise HTTPException(status_code=400, detail=f"unknown ticker: {ticker}")
    ticker_repo.upsert_ticker(
        ticker,
        name=name,
        sector=info.get("sector"),
        industry=info.get("industry"),
        market_cap_value=info.get("marketCap"),
        is_etf=quote_type == "ETF",
        in_universe=True,
    )


class TxCreate(BaseModel):
    account_id: UUID
    type: Literal["deposit", "withdraw", "buy", "sell"]
    ticker: str | None = None
    shares: Decimal | None = None
    price: Decimal | None = None
    amount: Decimal | None = None  # for deposit/withdraw; auto-derived for buy/sell
    occurred_at: datetime | None = None
    notes: str | None = None


@router.get("")
def list_transactions(
    user_id: CurrentUserId,
    account_id: UUID,
    limit: int = 500,
) -> list[dict[str, Any]]:
    return tx_repo.list_for_account(account_id, limit=limit)


@router.post("")
def create_transaction(payload: TxCreate, user_id: CurrentUserId) -> dict[str, Any]:
    if payload.type in ("deposit", "withdraw"):
        if payload.amount is None or payload.amount <= 0:
            raise HTTPException(400, "amount required and must be positive")
        signed = payload.amount if payload.type == "deposit" else -payload.amount
        row = tx_repo.insert(
            account_id=payload.account_id,
            type=payload.type,
            amount=signed,
            occurred_at=payload.occurred_at,
            notes=payload.notes,
        )
        return _serialize(row)

    if not payload.ticker or payload.shares is None or payload.price is None:
        raise HTTPException(400, "ticker, shares, price required for buy/sell")
    ticker = payload.ticker.upper()
    shares = Decimal(payload.shares)
    price = Decimal(payload.price)
    if shares <= 0 or price < 0:
        raise HTTPException(400, "shares must be > 0 and price >= 0")

    if payload.type == "buy":
        _ensure_ticker(ticker)
        cost = shares * price
        with get_db() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT shares, cost_basis FROM positions WHERE account_id = %s AND ticker = %s FOR UPDATE",
                (str(payload.account_id), ticker),
            )
            existing = cur.fetchone()
            if existing is None:
                new_shares = shares
                new_avg = price
            else:
                old_shares = Decimal(existing["shares"])
                old_avg = (
                    Decimal(existing["cost_basis"])
                    if existing["cost_basis"] is not None
                    else price
                )
                new_shares = old_shares + shares
                new_avg = (old_shares * old_avg + shares * price) / new_shares
            cur.execute(
                """
                INSERT INTO positions (account_id, ticker, shares, cost_basis, updated_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (account_id, ticker) DO UPDATE SET
                  shares = EXCLUDED.shares,
                  cost_basis = EXCLUDED.cost_basis,
                  updated_at = now()
                """,
                (str(payload.account_id), ticker, new_shares, new_avg),
            )
        row = tx_repo.insert(
            account_id=payload.account_id,
            type="buy",
            ticker=ticker,
            shares=shares,
            price=price,
            amount=-cost,
            occurred_at=payload.occurred_at,
            notes=payload.notes,
        )
        return _serialize(row)

    # sell
    try:
        result = position_repo.sell_position(
            account_id=payload.account_id,
            ticker=ticker,
            shares_sold=shares,
            sell_price=price,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    proceeds = shares * price
    # realized for this trade only (delta) — sell_position returns cumulative total
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT cost_basis FROM positions WHERE account_id = %s AND ticker = %s",
            (str(payload.account_id), ticker),
        )
        pos_row = cur.fetchone()
    avg_cost = (
        Decimal(pos_row["cost_basis"])
        if pos_row and pos_row["cost_basis"] is not None
        else None
    )
    realized_trade = (price - avg_cost) * shares if avg_cost is not None else None
    row = tx_repo.insert(
        account_id=payload.account_id,
        type="sell",
        ticker=ticker,
        shares=shares,
        price=price,
        amount=proceeds,
        realized_gain=realized_trade,
        occurred_at=payload.occurred_at,
        notes=payload.notes,
    )
    return _serialize(row)


def _serialize(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for k in ("id", "account_id"):
        if k in out and out[k] is not None:
            out[k] = str(out[k])
    for k in ("shares", "price", "amount", "realized_gain"):
        if k in out and out[k] is not None:
            out[k] = float(out[k])
    if "occurred_at" in out and out["occurred_at"] is not None:
        out["occurred_at"] = out["occurred_at"].isoformat()
    return out
