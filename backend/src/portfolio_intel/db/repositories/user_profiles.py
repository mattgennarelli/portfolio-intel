"""Repository for `user_profiles`, `user_profile_history`, `user_ticker_overrides`."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from datetime import date, datetime
from decimal import Decimal

from psycopg.types.json import Json

from ..client import get_db


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, UUID):
        return str(obj)
    return obj


def get_profile(user_id: UUID) -> dict[str, Any] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM user_profiles WHERE user_id = %s",
                (str(user_id),),
            )
            return cur.fetchone()


def upsert_profile(user_id: UUID, fields: dict[str, Any], reason: str | None = None) -> None:
    """Upsert profile and snapshot prior state to history."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM user_profiles WHERE user_id = %s", (str(user_id),))
            prior = cur.fetchone()
            if prior:
                cur.execute(
                    """
                    INSERT INTO user_profile_history (user_id, snapshot, reason)
                    VALUES (%s, %s, %s)
                    """,
                    (str(user_id), Json(_json_safe(prior)), reason),
                )

            allowed = {
                "themes",
                "risk_tolerance",
                "time_horizon",
                "max_single_position_pct",
                "max_etf_position_pct",
                "max_sector_pct",
                "max_industry_pct",
                "constraints",
                "rebalance_preferences",
                "alert_preferences",
                # IPS-style composition inputs (migration 0009)
                "cash_floor_pct",
                "broad_anchor_pct",
                "defensive_floor_pct",
            }
            payload = {k: v for k, v in fields.items() if k in allowed}
            if not payload:
                return

            insert_cols = ["user_id"] + list(payload.keys())
            json_keys = {"themes", "constraints", "rebalance_preferences", "alert_preferences"}
            values = {"user_id": str(user_id)}
            for k, v in payload.items():
                values[k] = Json(v) if k in json_keys else v

            placeholders = ", ".join(f"%({c})s" for c in insert_cols)
            update_clause = ", ".join(f"{c} = EXCLUDED.{c}" for c in payload.keys())

            cur.execute(
                f"""
                INSERT INTO user_profiles ({", ".join(insert_cols)}, updated_at)
                VALUES ({placeholders}, now())
                ON CONFLICT (user_id) DO UPDATE SET
                  {update_clause},
                  updated_at = now()
                """,
                values,
            )


def get_overrides(user_id: UUID, ticker: str) -> dict[str, Any] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM user_ticker_overrides WHERE user_id = %s AND ticker = %s",
                (str(user_id), ticker),
            )
            return cur.fetchone()


def upsert_override(
    user_id: UUID,
    ticker: str,
    *,
    thesis_override: str | None = None,
    conviction_override: int | None = None,
    position_size_override: float | None = None,
    thesis_break_conditions: list[str] | None = None,
) -> None:
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO user_ticker_overrides (user_id, ticker, thesis_override,
              conviction_override, position_size_override, thesis_break_conditions)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, ticker) DO UPDATE SET
              thesis_override = COALESCE(EXCLUDED.thesis_override, user_ticker_overrides.thesis_override),
              conviction_override = COALESCE(EXCLUDED.conviction_override, user_ticker_overrides.conviction_override),
              position_size_override = COALESCE(EXCLUDED.position_size_override, user_ticker_overrides.position_size_override),
              thesis_break_conditions = COALESCE(EXCLUDED.thesis_break_conditions, user_ticker_overrides.thesis_break_conditions),
              updated_at = now()
            """,
            (
                str(user_id),
                ticker,
                thesis_override,
                conviction_override,
                position_size_override,
                Json(thesis_break_conditions) if thesis_break_conditions is not None else None,
            ),
        )
