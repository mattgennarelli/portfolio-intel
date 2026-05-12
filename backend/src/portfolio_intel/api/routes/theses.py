"""Thesis endpoints — read current, history, force regenerate."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException

from ...db.repositories import theses as thesis_repo
from ...db.repositories import user_profiles as profile_repo
from ...theses.generate import generate_thesis
from ...theses.reconcile import reconciled_view
from ..deps import CurrentUserId

router = APIRouter()


@router.get("/{ticker}")
def get_current(ticker: str, user_id: CurrentUserId, account_id: UUID | None = None) -> dict[str, Any]:
    thesis = thesis_repo.get_current_thesis(user_id, ticker.upper(), account_id)
    if not thesis:
        raise HTTPException(status_code=404, detail="no current thesis")
    override = profile_repo.get_overrides(user_id, ticker.upper())
    return reconciled_view(thesis, override)


@router.get("/{ticker}/history")
def history(ticker: str, user_id: CurrentUserId, limit: int = 20) -> list[dict[str, Any]]:
    return thesis_repo.get_thesis_history(user_id, ticker.upper(), limit=limit)


@router.post("/{ticker}/regenerate")
def regenerate(
    ticker: str,
    account_id: UUID,
    user_id: CurrentUserId,
    background: BackgroundTasks,
) -> dict[str, str]:
    background.add_task(
        generate_thesis,
        user_id=user_id,
        account_id=account_id,
        ticker=ticker.upper(),
        purpose="tier1_event_triggered_thesis",
        trigger_reason="user_initiated",
    )
    return {"status": "queued"}
