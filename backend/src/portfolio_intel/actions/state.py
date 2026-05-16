"""Pure dedup + merge logic for action persistence.

The DB side lives in ``db/repositories/action_state.py``. This module owns the
algorithm: given a fresh set of proposals and the rows already persisted, decide
which proposals to insert, which to update, and which existing rows to mark
stale (i.e. no longer surfaced).

Dedupe key: a stable string per ``(trigger, ticker, target_slot_kind)``. Two
proposals that produce the same key map to the same DB row even if the
narrative or magnitude differs across runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

from .types import Action


def dedupe_key(action: Action) -> str:
    """Stable per-(trigger, ticker, slot) key. Survives narrative + magnitude churn."""
    ticker = action.ticker or "*"
    slot = action.target_slot_kind or "*"
    return f"{action.trigger.value}|{ticker}|{slot}"


@dataclass(frozen=True)
class StateDecision:
    """A single insert/update/stale decision."""

    kind: str  # "insert" | "update" | "stale"
    dedupe_key: str
    action: Action | None  # None for stale
    existing_row: dict[str, Any] | None = None


def merge_proposals(
    *,
    proposals: list[Action],
    existing: list[dict[str, Any]],
    now: datetime | None = None,
) -> list[StateDecision]:
    """Given new proposals and existing action_state rows, decide what to do.

    Rules:
      - If a proposal's dedupe_key matches a non-terminal existing row
        (state in {'suggested', 'snoozed'} past snooze_until), update last_seen +
        refresh narrative / magnitude / priority.
      - If it matches a terminal row (state in {'acted', 'dismissed'} or
        'snoozed' still in the future), the proposal is *suppressed* — i.e. no
        action returned. This is how dismissed/snoozed actions stay quiet.
      - If a proposal has no matching existing row → insert.
      - Any existing 'suggested' or unsnoozed row whose dedupe_key is not in the
        current proposal set → mark stale (UI hides it, but the row persists
        for audit history).
    """
    now = now or datetime.now(tz=timezone.utc)
    proposal_by_key = {dedupe_key(a): a for a in proposals}
    decisions: list[StateDecision] = []
    seen_keys: set[str] = set()

    for row in existing:
        key = row.get("dedupe_key")
        state = row.get("state")
        snoozed_until = row.get("snoozed_until")
        proposal = proposal_by_key.get(key)
        seen_keys.add(key)

        if proposal is None:
            # No fresh proposal for this row → mark stale if it's still active.
            if state == "suggested" or (state == "snoozed" and snoozed_until and snoozed_until <= now):
                decisions.append(StateDecision(kind="stale", dedupe_key=key, action=None, existing_row=row))
            continue

        # There IS a fresh proposal for this key.
        if state in {"acted", "dismissed"}:
            # User already decided — do not re-surface. No decision needed.
            continue
        if state == "snoozed" and snoozed_until and snoozed_until > now:
            # Still snoozed — skip.
            continue
        decisions.append(StateDecision(kind="update", dedupe_key=key, action=proposal, existing_row=row))

    for key, proposal in proposal_by_key.items():
        if key in seen_keys:
            continue
        decisions.append(StateDecision(kind="insert", dedupe_key=key, action=proposal))

    return decisions


def days_since(timestamp: datetime, now: datetime | None = None) -> int:
    now = now or datetime.now(tz=timezone.utc)
    return max(0, (now - timestamp).days)
