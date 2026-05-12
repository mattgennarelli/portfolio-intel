"""Auth: validate Supabase JWT in Authorization header."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Header, HTTPException, status

from ..config import get_settings
from ..db.client import get_supabase


def get_current_user_id(authorization: str | None = Header(default=None)) -> UUID:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()

    s = get_settings()
    if s.environment == "development" and s.app_user_id and token == "dev":
        return UUID(s.app_user_id)

    try:
        supabase = get_supabase()
        user = supabase.auth.get_user(token).user
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"invalid token: {exc}")
    if not user or not user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="user not found")
    return UUID(user.id)
