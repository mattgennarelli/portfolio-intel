"""PM Advisor endpoints — composition view, action chips, lazy thesis."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...actions.service import build_advisor_view
from ...theses.lazy import get_or_describe, get_or_generate
from ..deps import CurrentUserId

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/view")
def advisor_view(user_id: CurrentUserId, account_id: UUID | None = None) -> dict[str, Any]:
    """The chatbot-first dashboard's primary GET.

    Returns: regime, composition spec, model portfolio, diff, proposed actions,
    portfolio health summary. One round-trip per page load.
    """
    try:
        view = build_advisor_view(user_id=user_id, account_id=account_id)
    except Exception as exc:  # noqa: BLE001
        log.exception("advisor_view build failed")
        raise HTTPException(status_code=500, detail=f"advisor build failed: {exc}")
    return view.to_dict()


@router.get("/thesis/{ticker}")
def advisor_thesis(user_id: CurrentUserId, ticker: str) -> dict[str, Any]:
    """Lazy thesis for any ticker. Returns cached if present, otherwise deterministic.

    Never calls the LLM. Use the explicit ``/thesis/{ticker}/generate`` to opt in.
    """
    view = get_or_describe(ticker=ticker.upper(), user_id=user_id)
    return view.to_dict()


class GenerateThesisBody(BaseModel):
    account_id: UUID
    trigger_reason: str | None = Field(default=None, max_length=240)


@router.post("/thesis/{ticker}/generate")
def advisor_thesis_generate(
    user_id: CurrentUserId,
    ticker: str,
    body: GenerateThesisBody,
) -> dict[str, Any]:
    """Opt-in LLM thesis generation. Single call. Cached for subsequent reads."""
    view = get_or_generate(
        ticker=ticker.upper(),
        user_id=user_id,
        account_id=body.account_id,
        trigger_reason=body.trigger_reason,
    )
    return view.to_dict()


class ActionStateBody(BaseModel):
    state: str = Field(..., pattern="^(acted|dismissed|snoozed|suggested)$")
    snooze_days: int | None = Field(default=None, ge=1, le=180)


@router.post("/actions/{action_id}/state")
def update_action_state(
    user_id: CurrentUserId,
    action_id: UUID,
    body: ActionStateBody,
) -> dict[str, Any]:
    """Transition an action_state row: acted / dismissed / snoozed."""
    from ...db.repositories import action_state as repo

    snoozed_until = None
    if body.state == "snoozed":
        snoozed_until = datetime.now(tz=timezone.utc) + timedelta(days=body.snooze_days or 7)

    row = repo.mark_state(
        user_id=user_id,
        action_id=action_id,
        state=body.state,
        snoozed_until=snoozed_until,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="action_state row not found")
    return {"action": _serialize_row(row)}


@router.get("/actions")
def list_actions(user_id: CurrentUserId, include_terminal: bool = False) -> dict[str, Any]:
    """Surface persisted action_state rows. Excludes acted/dismissed by default."""
    from ...db.repositories import action_state as repo
    rows = repo.list_for_user(user_id, include_terminal=include_terminal)
    return {"actions": [_serialize_row(r) for r in rows]}


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for k, v in list(out.items()):
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif isinstance(v, UUID):
            out[k] = str(v)
    return out
