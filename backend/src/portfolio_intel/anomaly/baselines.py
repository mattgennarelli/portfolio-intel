"""Maintain rolling per-ticker mean/stdev baselines for anomaly z-scoring."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Sequence

import numpy as np

from ..constants import ANOMALY_BASELINE_MIN_DAYS
from ..db.client import get_db

log = logging.getLogger(__name__)


def upsert_baseline(ticker: str, metric: str, window_days: int, values: Sequence[float]) -> None:
    arr = np.asarray([v for v in values if v is not None and not np.isnan(v)], dtype=float)
    if arr.size < ANOMALY_BASELINE_MIN_DAYS:
        return
    mean = float(arr.mean())
    stdev = float(arr.std(ddof=0))
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO tier3_baselines (ticker, metric, window_days, mean, stdev, computed_at)
            VALUES (%s, %s, %s, %s, %s, now())
            ON CONFLICT (ticker, metric, window_days) DO UPDATE SET
              mean = EXCLUDED.mean,
              stdev = EXCLUDED.stdev,
              computed_at = now()
            """,
            (ticker, metric, window_days, mean, stdev),
        )


def get_baseline(ticker: str, metric: str, window_days: int) -> tuple[float, float] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mean, stdev FROM tier3_baselines WHERE ticker=%s AND metric=%s AND window_days=%s",
                (ticker, metric, window_days),
            )
            row = cur.fetchone()
            if not row or row["stdev"] in (None, 0):
                return None
            return float(row["mean"]), float(row["stdev"])
