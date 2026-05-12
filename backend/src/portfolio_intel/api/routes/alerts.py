"""Alert read endpoints + admin test send."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from ...alerts.telegram import send_message
from ...db.repositories import alerts as alert_repo
from ..deps import CurrentUserId

router = APIRouter()


@router.get("")
def list_alerts(user_id: CurrentUserId, days: int = 30) -> list[dict[str, Any]]:
    return alert_repo.list_recent(user_id, since_days=days)


@router.post("/test")
def send_test(user_id: CurrentUserId, message: str = "test from portfolio-intel") -> dict[str, Any]:
    return send_message(message)
