"""Repository for the ``action_state`` table (PM advisor persistence)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from psycopg.types.json import Json

from ..client import get_db


def list_for_user(user_id: UUID, *, include_terminal: bool = False) -> list[dict[str, Any]]:
    """Return existing action_state rows for a user.

    By default excludes terminal states (acted/dismissed). When include_terminal
    is True, returns the full audit trail.
    """
    sql = "SELECT * FROM action_state WHERE user_id = %s"
    if not include_terminal:
        sql += " AND state NOT IN ('acted', 'dismissed')"
    sql += " ORDER BY priority ASC, last_seen_at DESC"
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, (str(user_id),))
        return cur.fetchall()


def upsert_from_action(
    *,
    user_id: UUID,
    account_id: UUID | None,
    action: dict[str, Any],
    now: datetime | None = None,
) -> str:
    """Insert a new action_state row or update an existing one by dedupe_key.

    ``action`` is the dict produced by ``Action.to_dict()`` extended with
    ``dedupe_key``. Returns the row id.
    """
    now = now or datetime.now(tz=timezone.utc)
    sql = """
        INSERT INTO action_state (
          user_id, account_id, dedupe_key, action_kind, trigger, ticker,
          target_slot_kind, magnitude_pct, narrative, alternatives,
          composite_zscore, priority, state, first_seen_at, last_seen_at, updated_at
        )
        VALUES (
          %(user_id)s, %(account_id)s, %(dedupe_key)s, %(action_kind)s, %(trigger)s, %(ticker)s,
          %(target_slot_kind)s, %(magnitude_pct)s, %(narrative)s, %(alternatives)s,
          %(composite_zscore)s, %(priority)s, 'suggested', %(now)s, %(now)s, %(now)s
        )
        ON CONFLICT (user_id, dedupe_key) DO UPDATE SET
          account_id       = COALESCE(EXCLUDED.account_id, action_state.account_id),
          action_kind      = EXCLUDED.action_kind,
          trigger          = EXCLUDED.trigger,
          ticker           = EXCLUDED.ticker,
          target_slot_kind = EXCLUDED.target_slot_kind,
          magnitude_pct    = EXCLUDED.magnitude_pct,
          narrative        = EXCLUDED.narrative,
          alternatives     = EXCLUDED.alternatives,
          composite_zscore = EXCLUDED.composite_zscore,
          priority         = EXCLUDED.priority,
          state            = CASE
              WHEN action_state.state IN ('acted', 'dismissed') THEN action_state.state
              WHEN action_state.state = 'snoozed' AND action_state.snoozed_until > %(now)s THEN 'snoozed'
              ELSE 'suggested'
            END,
          last_seen_at     = %(now)s,
          updated_at       = %(now)s
        RETURNING id
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, {
            "user_id": str(user_id),
            "account_id": str(account_id) if account_id else None,
            "dedupe_key": action["dedupe_key"],
            "action_kind": action["kind"],
            "trigger": action["trigger"],
            "ticker": action.get("ticker"),
            "target_slot_kind": action.get("target_slot_kind"),
            "magnitude_pct": action.get("magnitude_pct"),
            "narrative": action.get("narrative"),
            "alternatives": Json(action.get("alternatives") or []),
            "composite_zscore": action.get("composite_zscore"),
            "priority": action.get("priority", 100),
            "now": now,
        })
        return str(cur.fetchone()["id"])


def mark_state(
    *,
    user_id: UUID,
    action_id: UUID | str,
    state: str,
    snoozed_until: datetime | None = None,
) -> dict[str, Any] | None:
    """Transition a row to acted / dismissed / snoozed."""
    if state not in {"acted", "dismissed", "snoozed", "suggested"}:
        raise ValueError(f"invalid state: {state}")
    extra: list[str] = []
    params: dict[str, Any] = {
        "user_id": str(user_id),
        "id": str(action_id),
        "state": state,
        "snoozed_until": snoozed_until,
    }
    if state == "acted":
        extra.append("acted_at = now()")
    elif state == "dismissed":
        extra.append("dismissed_at = now()")
    extra_sql = (", " + ", ".join(extra)) if extra else ""
    sql = f"""
        UPDATE action_state
        SET state = %(state)s,
            snoozed_until = %(snoozed_until)s,
            updated_at = now()
            {extra_sql}
        WHERE user_id = %(user_id)s AND id = %(id)s
        RETURNING *
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def mark_stale(*, user_id: UUID, dedupe_keys: list[str]) -> int:
    """Mark previously-suggested rows whose dedupe_key is no longer proposed.

    We don't drop the row — set its state to 'suggested' but flag last_seen_at
    in the past so the UI hides it from the active list. Concretely we move it
    to state='dismissed' with dismissed_at=null and a generic system reason so
    audit history shows it self-cleared. To avoid clobbering user action, we
    only update rows currently in state='suggested'.
    """
    if not dedupe_keys:
        return 0
    sql = """
        UPDATE action_state
        SET state = 'dismissed', dismissed_at = now(), updated_at = now(),
            narrative = COALESCE(narrative || ' [auto-cleared: no longer recommended]', '[auto-cleared]')
        WHERE user_id = %s AND state = 'suggested' AND dedupe_key = ANY(%s)
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, (str(user_id), dedupe_keys))
        return cur.rowcount


def get_by_id(user_id: UUID, action_id: UUID | str) -> dict[str, Any] | None:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM action_state WHERE user_id = %s AND id = %s",
            (str(user_id), str(action_id)),
        )
        return cur.fetchone()
