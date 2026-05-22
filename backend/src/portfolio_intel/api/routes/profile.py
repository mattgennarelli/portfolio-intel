"""User profile + per-ticker overrides."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ...db.repositories import user_profiles as profile_repo
from ..deps import CurrentUserId

router = APIRouter()


class ProfilePatch(BaseModel):
    themes: dict[str, float] | None = None
    risk_tolerance: int | None = None
    time_horizon: str | None = None
    max_single_position_pct: float | None = None
    max_sector_pct: float | None = None
    max_industry_pct: float | None = None
    constraints: list[str] | None = None
    rebalance_preferences: dict[str, Any] | None = None
    alert_preferences: dict[str, Any] | None = None
    # IPS-style composition inputs (migration 0009)
    cash_floor_pct: float | None = None
    broad_anchor_pct: float | None = None
    defensive_floor_pct: float | None = None
    reason: str | None = None


class OverridePatch(BaseModel):
    thesis_override: str | None = None
    conviction_override: int | None = None
    position_size_override: float | None = None
    thesis_break_conditions: list[str] | None = None


@router.get("")
def get_profile(user_id: CurrentUserId) -> dict[str, Any]:
    return profile_repo.get_profile(user_id) or {}


@router.patch("")
def patch_profile(payload: ProfilePatch, user_id: CurrentUserId) -> dict[str, Any]:
    fields = {k: v for k, v in payload.model_dump(exclude_none=True).items() if k != "reason"}
    profile_repo.upsert_profile(user_id, fields, reason=payload.reason)
    return profile_repo.get_profile(user_id) or {}


@router.get("/overrides/{ticker}")
def get_override(ticker: str, user_id: CurrentUserId) -> dict[str, Any]:
    return profile_repo.get_overrides(user_id, ticker.upper()) or {}


@router.patch("/overrides/{ticker}")
def patch_override(ticker: str, payload: OverridePatch, user_id: CurrentUserId) -> dict[str, Any]:
    profile_repo.upsert_override(user_id, ticker.upper(), **payload.model_dump(exclude_none=True))
    return profile_repo.get_overrides(user_id, ticker.upper()) or {}
