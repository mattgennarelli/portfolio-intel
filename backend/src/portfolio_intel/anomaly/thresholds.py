"""Configurable anomaly thresholds. Tunable via constants.ANOMALY_THRESHOLDS overrides."""

from __future__ import annotations

from ..constants import ANOMALY_THRESHOLDS


def threshold_for(metric: str, default: float = 3.0) -> float:
    return ANOMALY_THRESHOLDS.get(metric, default)


def is_anomalous(metric: str, z: float | None) -> bool:
    if z is None:
        return False
    t = threshold_for(metric)
    return abs(z) >= t
