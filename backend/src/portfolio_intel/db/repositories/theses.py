"""Repository for `theses` table."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg.types.json import Json

from ..client import get_db


def get_current_thesis(user_id: UUID, ticker: str, account_id: UUID | None = None) -> dict[str, Any] | None:
    sql = """
        SELECT * FROM theses
        WHERE user_id = %s AND ticker = %s AND status = 'current'
    """
    params: list[Any] = [str(user_id), ticker]
    if account_id is not None:
        sql += " AND account_id = %s"
        params.append(str(account_id))
    sql += " ORDER BY generated_at DESC LIMIT 1"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def get_thesis_history(user_id: UUID, ticker: str, limit: int = 20) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM theses
                WHERE user_id = %s AND ticker = %s
                ORDER BY generated_at DESC
                LIMIT %s
                """,
                (str(user_id), ticker, limit),
            )
            return cur.fetchall()


def insert_thesis(thesis: dict[str, Any]) -> str:
    """Insert a new thesis and supersede any prior current thesis for the same key.

    Returns the new thesis id. The prior current thesis (if any) is updated with
    status='superseded' and superseded_by pointing at the new thesis.
    """
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO theses (
                  user_id, account_id, ticker, model_used, factor_model_version,
                  trigger_event_id, trigger_reason,
                  recommendation, confidence, factor_scores,
                  headline, bull_case, bear_case, narrative,
                  thesis_break_conditions, what_changed_since_last, llm_disagreement,
                  key_metrics, citations, status
                )
                VALUES (
                  %(user_id)s, %(account_id)s, %(ticker)s, %(model_used)s, %(factor_model_version)s,
                  %(trigger_event_id)s, %(trigger_reason)s,
                  %(recommendation)s, %(confidence)s, %(factor_scores)s,
                  %(headline)s, %(bull_case)s, %(bear_case)s, %(narrative)s,
                  %(thesis_break_conditions)s, %(what_changed_since_last)s, %(llm_disagreement)s,
                  %(key_metrics)s, %(citations)s, %(status)s
                )
                RETURNING id
                """,
                {
                    "user_id": str(thesis["user_id"]),
                    "account_id": str(thesis["account_id"]),
                    "ticker": thesis["ticker"],
                    "model_used": thesis["model_used"],
                    "factor_model_version": thesis.get("factor_model_version"),
                    "trigger_event_id": thesis.get("trigger_event_id"),
                    "trigger_reason": thesis.get("trigger_reason"),
                    "recommendation": thesis["recommendation"],
                    "confidence": thesis.get("confidence"),
                    "factor_scores": Json(thesis.get("factor_scores")) if thesis.get("factor_scores") else None,
                    "headline": thesis["headline"],
                    "bull_case": thesis["bull_case"],
                    "bear_case": thesis["bear_case"],
                    "narrative": thesis["narrative"],
                    "thesis_break_conditions": Json(thesis["thesis_break_conditions"]),
                    "what_changed_since_last": thesis.get("what_changed_since_last"),
                    "llm_disagreement": thesis.get("llm_disagreement"),
                    "key_metrics": Json(thesis.get("key_metrics")) if thesis.get("key_metrics") else None,
                    "citations": Json(thesis.get("citations", [])),
                    "status": thesis.get("status", "current"),
                },
            )
            row = cur.fetchone()
            new_id = str(row["id"])
            cur.execute(
                """
                UPDATE theses
                SET status = 'superseded', superseded_by = %s
                WHERE user_id = %s AND account_id = %s AND ticker = %s
                  AND status = 'current' AND id <> %s
                """,
                (
                    new_id,
                    str(thesis["user_id"]),
                    str(thesis["account_id"]),
                    thesis["ticker"],
                    new_id,
                ),
            )
            return new_id


def days_since_last_thesis(user_id: UUID, ticker: str) -> int | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXTRACT(DAY FROM now() - MAX(generated_at)) AS days
                FROM theses
                WHERE user_id = %s AND ticker = %s
                """,
                (str(user_id), ticker),
            )
            row = cur.fetchone()
            if row is None or row["days"] is None:
                return None
            return int(row["days"])
