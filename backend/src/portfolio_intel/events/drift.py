"""Detect drift_alert events when a position's current weight has moved >5pp from target."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from ..constants import DRIFT_ALERT_PCT
from ..db.repositories import positions as position_repo

log = logging.getLogger(__name__)


def detect(*, account_id: UUID, ticker: str | None = None) -> list[dict[str, Any]]:
    drifts = position_repo.compute_account_drift(account_id)
    out: list[dict[str, Any]] = []
    for row in drifts:
        if ticker and row.get("ticker") != ticker:
            continue
        drift = row.get("drift_pp")
        if drift is None or abs(float(drift)) < DRIFT_ALERT_PCT:
            continue
        out.append(
            {
                "event_type": "drift_alert",
                "occurred_at": datetime.utcnow(),
                "source": "computed",
                "source_url": None,
                "materiality_score": min(0.4 + abs(float(drift)) / 50.0, 0.9),
                "raw_data": {
                    "ticker": row.get("ticker"),
                    "drift_pp": float(drift),
                    "current_weight_pct": float(row.get("current_weight_pct") or 0),
                    "target_weight_pct": float(row.get("target_weight_pct") or 0),
                },
            }
        )
    return out
