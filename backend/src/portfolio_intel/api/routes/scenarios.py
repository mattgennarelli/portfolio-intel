"""Scenario / stress testing endpoints (Phase 2)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ...db.repositories import positions as position_repo
from ...scenarios.correlation import correlation_matrix
from ...scenarios.factor_exposure import portfolio_factor_exposure
from ...scenarios.stress_test import run as run_stress
from ..deps import CurrentUserId

router = APIRouter()


@router.get("/correlation")
def correlation(user_id: CurrentUserId, lookback_days: int = 252) -> dict[str, Any]:
    positions = position_repo.list_for_user(user_id)
    tickers = sorted({p["ticker"] for p in positions})
    return correlation_matrix(tickers, lookback_days=lookback_days)


@router.get("/factor-exposure")
def factor_exposure(user_id: CurrentUserId) -> dict[str, Any]:
    holdings = position_repo.list_for_user(user_id)
    return portfolio_factor_exposure(holdings)


class StressTestRequest(BaseModel):
    scenario: str


@router.post("/stress-test")
def stress_test(payload: StressTestRequest, user_id: CurrentUserId) -> dict[str, Any]:
    holdings = position_repo.list_for_user(user_id)
    return run_stress(payload.scenario, holdings=holdings)
