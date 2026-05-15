"""Holdings endpoints."""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...db.repositories import positions as position_repo
from ...db.repositories import theses as thesis_repo
from ...db.repositories import tickers as ticker_repo
from ..deps import CurrentUserId

log = logging.getLogger(__name__)
router = APIRouter()


def _ensure_ticker(ticker: str) -> None:
    """Bootstrap a tickers row via yfinance if not already present.

    positions.ticker has a FK to tickers.ticker, so adding a brand-new symbol
    requires a tickers row to exist first.
    """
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


class PositionUpsert(BaseModel):
    account_id: UUID
    ticker: str
    shares: Decimal
    cost_basis: Decimal | None = None
    acquired_at: date | None = None
    target_weight_pct: Decimal | None = None
    notes: str | None = None


@router.get("")
def list_holdings(user_id: CurrentUserId, account_id: UUID | None = None) -> list[dict[str, Any]]:
    if account_id:
        return position_repo.list_for_account(account_id)
    return position_repo.list_for_user(user_id)


@router.get("/{ticker}")
def get_holding(ticker: str, user_id: CurrentUserId) -> dict[str, Any]:
    positions = [p for p in position_repo.list_for_user(user_id) if p["ticker"] == ticker]
    if not positions:
        raise HTTPException(status_code=404, detail=f"no position in {ticker}")
    thesis = thesis_repo.get_current_thesis(user_id, ticker)
    return {"positions": positions, "thesis": thesis}


@router.post("")
def upsert_holding(payload: PositionUpsert, user_id: CurrentUserId) -> dict[str, str]:
    ticker = payload.ticker.upper()
    _ensure_ticker(ticker)
    position_repo.upsert_position(
        account_id=payload.account_id,
        ticker=ticker,
        shares=payload.shares,
        cost_basis=payload.cost_basis,
        acquired_at=payload.acquired_at,
        target_weight_pct=payload.target_weight_pct,
        notes=payload.notes,
    )
    return {"status": "ok"}


class SellPayload(BaseModel):
    account_id: UUID
    ticker: str
    shares_sold: Decimal
    sell_price: Decimal | None = None


@router.post("/sell")
def sell_holding(payload: SellPayload, user_id: CurrentUserId) -> dict[str, Any]:
    try:
        row = position_repo.sell_position(
            account_id=payload.account_id,
            ticker=payload.ticker.upper(),
            shares_sold=payload.shares_sold,
            sell_price=payload.sell_price,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "status": "ok",
        "shares": float(row["shares"]),
        "realized_gain": float(row["realized_gain"]),
    }


@router.delete("/{position_id}")
def delete_holding(position_id: UUID, user_id: CurrentUserId) -> dict[str, str]:
    position_repo.delete_position(position_id)
    return {"status": "deleted"}


@router.get("/{ticker}/drift")
def position_drift(ticker: str, account_id: UUID, user_id: CurrentUserId) -> dict[str, Any]:
    drifts = [d for d in position_repo.compute_account_drift(account_id) if d["ticker"] == ticker]
    if not drifts:
        raise HTTPException(status_code=404, detail="ticker not found in account")
    return drifts[0]
