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


def test_add_when_held_and_modest_positive():
    assert bucket_for_zscore(0.5, held=True) == "ADD"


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
