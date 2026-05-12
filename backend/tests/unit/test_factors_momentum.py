"""Unit tests for momentum factor computation."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from portfolio_intel.factors.momentum import compute


def _synthetic_history(annualized_return: float = 0.20, n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    daily = (1 + annualized_return) ** (1 / 252) - 1
    rets = rng.normal(loc=daily, scale=0.01, size=n)
    closes = 100 * np.cumprod(1 + rets)
    dates = [date.today() - timedelta(days=n - i) for i in range(n)]
    return pd.DataFrame({"close": closes, "adj_close": closes}, index=dates)


def test_momentum_positive_for_uptrend():
    out = compute(_synthetic_history(annualized_return=0.30))
    assert out["price_vs_200ma"] is not None
    assert out["price_vs_200ma"] > 0


def test_momentum_negative_for_downtrend():
    out = compute(_synthetic_history(annualized_return=-0.30))
    assert out["price_vs_200ma"] is not None
    assert out["price_vs_200ma"] < 0


def test_momentum_handles_short_history():
    out = compute(_synthetic_history(n=10))
    assert out["return_12_1"] is None
    assert out["price_vs_200ma"] is None
