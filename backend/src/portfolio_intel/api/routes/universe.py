"""Universe browsing endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ...db.client import get_db
from ...db.repositories import tickers as ticker_repo
from ..deps import CurrentUserId, pagination

router = APIRouter()


@router.get("")
def list_universe(
    user_id: CurrentUserId,
    pag: dict = Depends(pagination),
    sector: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    sql = "SELECT * FROM tickers WHERE in_universe = TRUE"
    params: list[Any] = []
    if sector:
        sql += " AND sector = %s"
        params.append(sector)
    if search:
        sql += " AND (ticker ILIKE %s OR name ILIKE %s)"
        params.extend([f"%{search}%"] * 2)
    sql += " ORDER BY ticker LIMIT %s OFFSET %s"
    params.extend([pag["limit"], pag["offset"]])
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    return {"items": rows, "limit": pag["limit"], "offset": pag["offset"]}


@router.get("/{ticker}")
def get_ticker(ticker: str, user_id: CurrentUserId) -> dict[str, Any]:
    row = ticker_repo.get_ticker(ticker.upper())
    if not row:
        raise HTTPException(status_code=404, detail="ticker not in universe")
    return row


@router.get("/{ticker}/anomalies")
def get_anomalies(ticker: str, user_id: CurrentUserId, limit: int = 20) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM anomaly_scans
                WHERE ticker = %s
                ORDER BY scan_at DESC
                LIMIT %s
                """,
                (ticker.upper(), limit),
            )
            return cur.fetchall()
