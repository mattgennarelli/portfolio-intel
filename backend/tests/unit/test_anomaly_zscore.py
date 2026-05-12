"""Unit tests for anomaly z-score and threshold logic."""

from __future__ import annotations

from portfolio_intel.anomaly.thresholds import is_anomalous, threshold_for
from portfolio_intel.anomaly.zscore import zscore


def test_zscore_basic():
    assert zscore(10.0, mean=5.0, stdev=2.5) == 2.0
    assert zscore(0.0, mean=5.0, stdev=2.5) == -2.0


def test_zscore_returns_none_on_zero_stdev():
    assert zscore(10.0, mean=5.0, stdev=0) is None


def test_zscore_returns_none_on_none_observed():
    assert zscore(None, mean=5.0, stdev=1.0) is None


def test_threshold_lookup_returns_default_for_unknown():
    assert threshold_for("unknown_metric", default=2.0) == 2.0


def test_is_anomalous_above_threshold():
    assert is_anomalous("price_return", 3.5) is True


def test_is_not_anomalous_below_threshold():
    assert is_anomalous("price_return", 1.0) is False
