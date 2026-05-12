"""Compute current-vs-baseline z-score for a single observation."""

from __future__ import annotations


def zscore(observed: float | None, mean: float, stdev: float) -> float | None:
    if observed is None or stdev <= 0:
        return None
    return (observed - mean) / stdev
