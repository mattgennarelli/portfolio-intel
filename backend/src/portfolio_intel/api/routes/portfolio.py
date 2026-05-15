"""Portfolio-level endpoints: account snapshot, target weight surface, live prices."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException

from ...db.repositories import positions as position_repo
from ...portfolio.snapshot import account_snapshot
from ..deps import CurrentUserId

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/snapshot")
def snapshot(user_id: CurrentUserId, account_id: UUID | None = None) -> dict[str, Any]:
    """Return PM view for an account: target / current / drift / $ + share deltas.

    If `account_id` is omitted, picks the first account the user owns.
    """
    positions = position_repo.list_for_user(user_id)
    if not positions:
        raise HTTPException(status_code=404, detail="no positions")

    if account_id is None:
        account_id = positions[0]["account_id"]
        if not isinstance(account_id, UUID):
            account_id = UUID(str(account_id))

    account_ids = {p["account_id"] for p in positions}
    account_id_str = str(account_id)
    if account_id_str not in {str(a) for a in account_ids}:
        raise HTTPException(status_code=403, detail="account does not belong to user")

    return account_snapshot(account_id)


@router.get("/live-prices")
def live_prices(user_id: CurrentUserId, account_id: UUID | None = None) -> dict[str, Any]:
    """Return {ticker: last_price} for an account's holdings via yfinance.

    Lightweight: no DB write. Intended for the dashboard to poll every ~30s and
    recompute drift / deltas / bucket client-side. After-hours yfinance returns
    the regular-session close, which is the freshest truth until next open.
    """
    positions = position_repo.list_for_user(user_id)
    if not positions:
        return {"prices": {}}

    if account_id is None:
        account_id = positions[0]["account_id"]
        if not isinstance(account_id, UUID):
            account_id = UUID(str(account_id))

    account_ids_for_user = {str(p["account_id"]) for p in positions}
    if str(account_id) not in account_ids_for_user:
        raise HTTPException(status_code=403, detail="account does not belong to user")

    tickers = sorted({p["ticker"] for p in positions if str(p["account_id"]) == str(account_id)})

    import yfinance as yf

    out: dict[str, float | None] = {}
    for t in tickers:
        try:
            info = yf.Ticker(t).fast_info
            price = getattr(info, "last_price", None)
            out[t] = float(price) if price is not None else None
        except Exception as exc:  # noqa: BLE001
            log.warning("live price fetch failed for %s: %s", t, exc)
            out[t] = None
    return {"prices": out}
