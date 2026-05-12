"""Detect when the active recommendation bucket has changed since the prior factor score."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..constants import RECOMMENDATION_BUCKETS_ORDER
from ..db.repositories import factor_scores as score_repo

log = logging.getLogger(__name__)


def detect(ticker: str) -> list[dict[str, Any]]:
    scores = score_repo.get_two_latest_scores(ticker)
    if len(scores) < 2:
        return []
    latest, prior = scores[0], scores[1]
    new_rec = (latest.get("recommendation") or "").upper()
    old_rec = (prior.get("recommendation") or "").upper()
    if not new_rec or not old_rec or new_rec == old_rec:
        return []
    if not _is_meaningful_change(old_rec, new_rec):
        return []
    confidence = float(latest.get("confidence") or 0)
    if confidence < 0.4:
        return []
    return [
        {
            "event_type": "recommendation_change",
            "occurred_at": latest.get("computed_at") or datetime.utcnow(),
            "source": "factor_engine",
            "source_url": None,
            "materiality_score": 0.85,
            "raw_data": {
                "from_bucket": old_rec,
                "to_bucket": new_rec,
                "confidence": confidence,
                "factor_model_version": latest.get("model_version"),
            },
        }
    ]


def _is_meaningful_change(old: str, new: str) -> bool:
    """Skip flickers like HOLD ↔ ADD which are state-driven, not recommendation-driven."""
    held_state_pairs = {("HOLD", "ADD"), ("ADD", "HOLD"), ("HOLD", "TRIM"), ("TRIM", "HOLD")}
    if (old, new) in held_state_pairs:
        return False
    try:
        return abs(RECOMMENDATION_BUCKETS_ORDER.index(old) - RECOMMENDATION_BUCKETS_ORDER.index(new)) >= 1
    except ValueError:
        return True
