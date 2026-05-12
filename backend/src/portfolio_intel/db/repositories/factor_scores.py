"""Repository for `factor_scores` and `factor_weight_versions`."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from psycopg.types.json import Json

from ..client import get_db


def get_active_weight_version() -> dict[str, Any]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM factor_weight_versions WHERE is_active = TRUE LIMIT 1"
            )
            row = cur.fetchone()
            if row is None:
                raise RuntimeError("No active factor_weight_versions row — apply migration 0002.")
            return row


def get_weight_version(version_name: str) -> dict[str, Any] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM factor_weight_versions WHERE version_name = %s",
                (version_name,),
            )
            return cur.fetchone()


def insert_factor_score(score: dict[str, Any]) -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO factor_scores (
                  ticker, model_version,
                  value_score, quality_score, growth_score,
                  momentum_score, sentiment_score, technical_score,
                  composite_score, composite_zscore,
                  recommendation, confidence, raw_features
                )
                VALUES (
                  %(ticker)s, %(model_version)s,
                  %(value_score)s, %(quality_score)s, %(growth_score)s,
                  %(momentum_score)s, %(sentiment_score)s, %(technical_score)s,
                  %(composite_score)s, %(composite_zscore)s,
                  %(recommendation)s, %(confidence)s, %(raw_features)s
                )
                RETURNING id
                """,
                {
                    "ticker": score["ticker"],
                    "model_version": score["model_version"],
                    "value_score": score.get("value_score"),
                    "quality_score": score.get("quality_score"),
                    "growth_score": score.get("growth_score"),
                    "momentum_score": score.get("momentum_score"),
                    "sentiment_score": score.get("sentiment_score"),
                    "technical_score": score.get("technical_score"),
                    "composite_score": score.get("composite_score"),
                    "composite_zscore": score.get("composite_zscore"),
                    "recommendation": score.get("recommendation"),
                    "confidence": score.get("confidence"),
                    "raw_features": Json(score.get("raw_features", {})),
                },
            )
            return str(cur.fetchone()["id"])


def get_latest_score(ticker: str) -> dict[str, Any] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM factor_scores
                WHERE ticker = %s
                ORDER BY computed_at DESC
                LIMIT 1
                """,
                (ticker,),
            )
            return cur.fetchone()


def get_two_latest_scores(ticker: str) -> list[dict[str, Any]]:
    """Return the two most recent factor scores; used by recommendation_change detection."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM factor_scores
                WHERE ticker = %s
                ORDER BY computed_at DESC
                LIMIT 2
                """,
                (ticker,),
            )
            return cur.fetchall()
