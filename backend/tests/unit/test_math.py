from __future__ import annotations

import math

import numpy as np

from portfolio_intel.utils.math import nan_mean, percentile_rank, safe_div, winsorize, zscore


def test_safe_div():
    assert safe_div(10, 2) == 5
    assert safe_div(10, 0) is None
    assert safe_div(None, 1) is None


def test_zscore_centered_on_mean():
    arr = zscore([1.0, 2.0, 3.0, 4.0, 5.0])
    assert arr.mean() == 0.0


def test_zscore_unit_variance():
    arr = zscore([1.0, 2.0, 3.0, 4.0, 5.0])
    assert math.isclose(arr.std(ddof=0), 1.0, rel_tol=1e-6)


def test_winsorize_caps_extremes():
    out = winsorize([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 100], lower=0.05, upper=0.95)
    assert max(out) < 100


def test_nan_mean_skips_none():
    assert nan_mean([1.0, None, 3.0]) == 2.0
    assert nan_mean([None, None]) is None


def test_percentile_rank_extremes():
    assert percentile_rank(0, [1, 2, 3, 4]) == 0.0
    assert percentile_rank(5, [1, 2, 3, 4]) == 1.0
