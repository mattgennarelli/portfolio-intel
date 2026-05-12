"""Holdings endpoints."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...db.repositories import positions as position_repo
from ...db.repositories import theses as thesis_repo
from ..deps import CurrentUserId

router = APIRouter()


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
    position_repo.upsert_position(
        account_id=payload.account_id,
        ticker=payload.ticker.upper(),
        shares=payload.shares,
        cost_basis=payload.cost_basis,
        acquired_at=payload.acquired_at,
        target_weight_pct=payload.target_weight_pct,
        notes=payload.notes,
    )
    return {"status": "ok"}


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
