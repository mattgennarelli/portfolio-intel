"""Common FastAPI dependencies: pagination, account scope filter."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Query

from .auth import get_current_user_id

CurrentUserId = Annotated[UUID, Depends(get_current_user_id)]


def pagination(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, int]:
    return {"limit": limit, "offset": offset}
