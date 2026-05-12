"""Phase 2: assemble feature matrix + forward-return labels for XGBoost training.

Pulls from prices_daily + fundamentals + factor_scores. Walk-forward partitioning
done by `walk_forward.py`.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from ...db.client import get_db


def build_dataset(*, since: date, until: date) -> pd.DataFrame:
    """Return one row per (ticker, recommendation_date) with features + labels."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ticker, recommendation_date, composite_score, recommendation,
                       actual_return_30d, actual_return_60d, actual_return_90d, actual_return_180d,
                       sector_return_30d, sector_return_60d, sector_return_90d, sector_return_180d
                FROM shadow_mode_runs
                WHERE recommendation_date BETWEEN %s AND %s
                """,
                (since, until),
            )
            rows = cur.fetchall()
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    for h in (30, 60, 90, 180):
        df[f"alpha_{h}d"] = df[f"actual_return_{h}d"] - df[f"sector_return_{h}d"]
    return df
