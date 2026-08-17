"""Unit tests for recommendation bucket assignment."""

from __future__ import annotations

from portfolio_intel.factors.recommend import bucket_for_zscore, confidence_from_factors


def test_strong_buy_threshold():
    assert bucket_for_zscore(2.0, held=False) == "STRONG_BUY"
    assert bucket_for_zscore(1.6, held=False) == "STRONG_BUY"


def test_buy_when_z_high():
    assert bucket_for_zscore(1.0, held=False) == "BUY"


def test_avoid_when_z_low_and_not_held():
    assert bucket_for_zscore(-1.0, held=False) == "AVOID"
    assert bucket_for_zscore(-2.0, held=False) == "AVOID"


def test_sell_when_z_low_and_held():
    assert bucket_for_zscore(-1.0, held=True) == "SELL"
    assert bucket_for_zscore(-2.0, held=True) == "STRONG_SELL"


def test_add_when_held_modest_positive_and_underweight():
    """Per ADR 011, ADD only fires when conviction is positive AND the position
    is meaningfully underweight (drift_pp < DRIFT_UNDERWEIGHT_PP). At target,
    a modest positive z stays HOLD — winners don't get added to mechanically."""
    assert bucket_for_zscore(0.5, held=True, drift_pp=-2.0) == "ADD"


def test_hold_when_held_modest_positive_at_target():
    assert bucket_for_zscore(0.5, held=True, drift_pp=0.0) == "HOLD"
    assert bucket_for_zscore(0.5, held=True) == "HOLD"  # drift_pp=None → HOLD


def test_trim_when_held_negative_z_and_overweight():
    """Inverse of ADD: weak conviction + overweight → TRIM."""
    assert bucket_for_zscore(-0.4, held=True, drift_pp=8.0) == "TRIM"


def test_trim_default_when_held_negative_z_no_drift():
    assert bucket_for_zscore(-0.4, held=True) == "TRIM"


def test_hold_when_z_near_zero():
    assert bucket_for_zscore(0.0, held=True) == "HOLD"
    assert bucket_for_zscore(0.0, held=False) == "HOLD"


def test_watch_for_none():
    assert bucket_for_zscore(None, held=False) == "WATCH"


def test_confidence_higher_for_aligned_groups():
    score = {
        "value_score": 1.0, "quality_score": 1.0, "growth_score": 1.0,
        "momentum_score": 1.0, "sentiment_score": 1.0, "technical_score": 1.0,
        "composite_zscore": 1.5,
    }
    assert confidence_from_factors(score) > 0.7


def test_confidence_lower_for_mixed_groups():
    score = {
        "value_score": 1.0, "quality_score": -1.0, "growth_score": 1.0,
        "momentum_score": -1.0, "sentiment_score": 1.0, "technical_score": -1.0,
        "composite_zscore": 0.1,
    }
    assert confidence_from_factors(score) < 0.6
