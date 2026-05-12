"""Aggregate shadow_mode_runs by recommendation bucket; produce pass/fail decision."""

from __future__ import annotations

import logging
from typing import Any

from ..db.client import get_db

log = logging.getLogger(__name__)


def validate_runs(*, factor_model_version: str) -> dict[str, Any]:
    """Aggregate alpha by bucket and apply pass criteria from ADR 005."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT recommendation,
                       COUNT(*) AS n,
                       AVG(actual_return_30d - sector_return_30d) AS alpha_30d,
                       AVG(actual_return_60d - sector_return_60d) AS alpha_60d,
                       AVG(actual_return_90d - sector_return_90d) AS alpha_90d,
                       AVG(actual_return_180d - sector_return_180d) AS alpha_180d
                FROM shadow_mode_runs
                WHERE factor_model_version = %s
                GROUP BY recommendation
                ORDER BY recommendation
                """,
                (factor_model_version,),
            )
            rows = cur.fetchall()

    by_bucket = {row["recommendation"]: row for row in rows}
    buy_alpha_30 = _f(by_bucket.get("BUY"), "alpha_30d")
    buy_alpha_90 = _f(by_bucket.get("BUY"), "alpha_90d")
    avoid_alpha_30 = _f(by_bucket.get("AVOID"), "alpha_30d")
    avoid_alpha_90 = _f(by_bucket.get("AVOID"), "alpha_90d")
    buy_n = (by_bucket.get("BUY") or {}).get("n", 0)
    avoid_n = (by_bucket.get("AVOID") or {}).get("n", 0)

    passed = (
        buy_alpha_30 is not None and buy_alpha_30 > 0
        and buy_alpha_90 is not None and buy_alpha_90 > 0
        and avoid_alpha_30 is not None and avoid_alpha_30 < 0
        and avoid_alpha_90 is not None and avoid_alpha_90 < 0
        and (buy_n or 0) >= 30
        and (avoid_n or 0) >= 30
    )

    return {
        "factor_model_version": factor_model_version,
        "passed": passed,
        "by_bucket": {k: dict(v) for k, v in by_bucket.items()},
        "criteria": {
            "buy_alpha_30d_positive": buy_alpha_30 is not None and buy_alpha_30 > 0,
            "buy_alpha_90d_positive": buy_alpha_90 is not None and buy_alpha_90 > 0,
            "avoid_alpha_30d_negative": avoid_alpha_30 is not None and avoid_alpha_30 < 0,
            "avoid_alpha_90d_negative": avoid_alpha_90 is not None and avoid_alpha_90 < 0,
            "buy_sample_size_ge_30": (buy_n or 0) >= 30,
            "avoid_sample_size_ge_30": (avoid_n or 0) >= 30,
        },
    }


def _f(d: dict[str, Any] | None, k: str) -> float | None:
    if not d or d.get(k) is None:
        return None
    return float(d[k])
