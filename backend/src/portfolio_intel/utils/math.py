"""Math helpers — winsorize, z-score, percentile rank."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import numpy as np


def winsorize(values: Sequence[float], lower: float = 0.01, upper: float = 0.99) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return np.asarray([], dtype=float)
    lo, hi = np.quantile(arr, [lower, upper])
    full = np.asarray(values, dtype=float)
    return np.clip(full, lo, hi)


def zscore(values: Sequence[float]) -> np.ndarray:
    """Standard z-score; returns array of same length, NaN-safe.

    NaN inputs stay NaN in the output (a missing observation has no z-score).
    Zero-variance windows return 0 for valid positions, NaN for missing.
    """
    arr = np.asarray(values, dtype=float)
    valid_mask = ~np.isnan(arr)
    if not valid_mask.any():
        return arr
    valid = arr[valid_mask]
    mean = valid.mean()
    std = valid.std(ddof=0)
    if std == 0 or math.isnan(std):
        out = np.full_like(arr, np.nan)
        out[valid_mask] = 0.0
        return out
    return (arr - mean) / std


def safe_div(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den == 0:
        return None
    return num / den


def nan_mean(values: Iterable[float | None]) -> float | None:
    arr = np.asarray([v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))], dtype=float)
    if arr.size == 0:
        return None
    return float(arr.mean())


def percentile_rank(value: float, distribution: Sequence[float]) -> float:
    """Return percentile rank (0-1) of value within distribution."""
    arr = np.asarray([d for d in distribution if d is not None and not math.isnan(d)], dtype=float)
    if arr.size == 0:
        return 0.5
    return float((arr < value).sum() / arr.size)
