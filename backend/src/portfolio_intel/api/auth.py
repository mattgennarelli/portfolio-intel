"""Auth: validate the Supabase JWT and admit only the app owner.

This is a single-user app. Every route depends on `get_current_user_id`, so a
valid session belonging to anyone but APP_USER_ID cannot read, write or spend.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import Header, HTTPException, status

from ..config import get_settings
from ..db.client import get_supabase


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_current_user_id(authorization: str | None = Header(default=None)) -> UUID:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise _unauthorized("missing bearer token")
    token = authorization.split(" ", 1)[1].strip()

    s = get_settings()
    if not s.app_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="APP_USER_ID is not set")
    owner = UUID(s.app_user_id)

    # Local convenience only. ENVIRONMENT defaults to production.
    if s.environment == "development" and token == "dev":
        return owner

    try:
        user = get_supabase().auth.get_user(token).user
    except Exception as exc:
        raise _unauthorized("invalid token") from exc
    if not user or not user.id:
        raise _unauthorized("user not found")
    if UUID(user.id) != owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not the owner of this app")
    return owner
