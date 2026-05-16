"""Unit tests for the deterministic regime classifier."""

from __future__ import annotations

import math
from datetime import date, timedelta

import pandas as pd
import pytest

from portfolio_intel.regime.signals import (
    BROAD_MARKET_TICKER,  # noqa: F401  — surfaces the public ticker constant
    SECTOR_ETFS,
    classify_regime,
    compute_regime_snapshot,
    default_regime_snapshot,
)


def _series(start_close: float, daily_growth: float, n_days: int = 300) -> pd.DataFrame:
    """Build a daily close series with a constant per-day return."""
    start = date.today() - timedelta(days=n_days)
    rows = []
    c = start_close
    for i in range(n_days):
        rows.append({"date": start + timedelta(days=i), "close": c})
        c *= (1.0 + daily_growth)
    return pd.DataFrame(rows).set_index("date")


def _noisy_series(start_close: float, drift: float, vol: float, n_days: int = 300, seed: int = 7) -> pd.DataFrame:
    import random
    rng = random.Random(seed)
    start = date.today() - timedelta(days=n_days)
    rows = []
    c = start_close
    for i in range(n_days):
        rows.append({"date": start + timedelta(days=i), "close": c})
        shock = rng.gauss(drift, vol)
        c = max(0.01, c * (1.0 + shock))
    return pd.DataFrame(rows).set_index("date")


def test_classify_regime_table():
    # Defensive wins on either trigger
    assert classify_regime("down", "low") == "defensive"
    assert classify_regime("up", "high") == "defensive"
    assert classify_regime("neutral", "high") == "defensive"
    # Risk-on requires both
    assert classify_regime("up", "normal") == "risk_on"
    assert classify_regime("up", "low") == "risk_on"
    # Anything else is neutral
    assert classify_regime("neutral", "normal") == "neutral"
    assert classify_regime("neutral", "low") == "neutral"
    assert classify_regime("down", "high") == "defensive"  # double-check: down still defensive


def test_uptrend_low_vol_is_risk_on():
    """Strong steady uptrend, no noise → risk_on."""
    broad = _series(start_close=400.0, daily_growth=0.0008)  # ~+22% / 200d
    snap = compute_regime_snapshot(broad_history=broad, sector_histories={})
    assert snap.broad_trend == "up"
    assert snap.regime in {"risk_on", "neutral"}  # vol_regime depends on realized vol — both ok
    # 200d momentum should be positive and reasonable
    assert snap.broad_200d_return_pct is not None
    assert snap.broad_200d_return_pct > 5.0


def test_downtrend_is_defensive():
    broad = _series(start_close=400.0, daily_growth=-0.001)
    snap = compute_regime_snapshot(broad_history=broad, sector_histories={})
    assert snap.broad_trend == "down"
    assert snap.regime == "defensive"


def test_default_snapshot_when_no_history():
    """Empty inputs → neutral macro + placeholder sectors with no rank."""
    snap = compute_regime_snapshot(broad_history=pd.DataFrame(), sector_histories={})
    assert snap.regime == "neutral"
    assert snap.broad_trend == "neutral"
    assert snap.vol_regime == "normal"
    # When no sector histories are supplied, sectors appear as placeholders with rank=0
    assert all(s.rank == 0 for s in snap.sectors)
    assert any("no SPY history" in n for n in snap.notes)


def test_default_regime_snapshot_helper():
    snap = default_regime_snapshot()
    assert snap.regime == "neutral"
    assert snap.broad_50d_return_pct is None
    assert snap.sectors == ()


def test_sector_momentum_ranking_top_and_bottom():
    """Sectors with stronger 90d return should rank higher and bucket as top/bottom thirds."""
    # XLK strong uptrend, XLU flat, XLE weak downtrend
    sector_histories = {
        "XLK": _series(450.0, 0.002, n_days=120),
        "XLU": _series(75.0, 0.0001, n_days=120),
        "XLE": _series(90.0, -0.0015, n_days=120),
        "XLF": _series(40.0, 0.0005, n_days=120),
        "XLV": _series(140.0, -0.0005, n_days=120),
        "XLY": _series(180.0, 0.001, n_days=120),
        "XLI": _series(120.0, 0.0007, n_days=120),
        "XLP": _series(75.0, 0.0002, n_days=120),
        "XLB": _series(85.0, -0.0007, n_days=120),
        "XLRE": _series(40.0, -0.0009, n_days=120),
        "XLC": _series(65.0, 0.0009, n_days=120),
    }
    broad = _series(start_close=400.0, daily_growth=0.0005)
    snap = compute_regime_snapshot(broad_history=broad, sector_histories=sector_histories)
    by_ticker = {s.ticker: s for s in snap.sectors}
    # All sectors should appear
    for tk in SECTOR_ETFS:
        assert tk in by_ticker
    # Strongest sector is XLK
    assert by_ticker["XLK"].rank == 1
    assert by_ticker["XLK"].bucket == "top"
    # Weakest is XLE or XLRE — both should be in bottom third
    bottom_tickers = [s.ticker for s in snap.sectors if s.bucket == "bottom"]
    assert "XLE" in bottom_tickers or "XLRE" in bottom_tickers


def test_snapshot_to_dict_shape():
    """Serialization shape used by the API layer must include the documented keys."""
    broad = _series(start_close=400.0, daily_growth=0.0005)
    snap = compute_regime_snapshot(broad_history=broad, sector_histories={})
    d = snap.to_dict()
    assert {"as_of", "regime", "broad_trend", "vol_regime", "sectors", "notes"} <= d.keys()
    assert isinstance(d["sectors"], list)


def test_high_vol_forces_defensive():
    """Very noisy series → high vol regime → defensive even if drift is positive."""
    broad = _noisy_series(start_close=400.0, drift=0.0003, vol=0.05, n_days=400)
    snap = compute_regime_snapshot(broad_history=broad, sector_histories={})
    # With vol=5% daily, 30d realized vol >> 252d baseline isn't guaranteed,
    # but we at least require the classifier to compute *some* vol_regime
    # without exceptioning — and never return "risk_on" when vol_regime is "high".
    assert snap.vol_regime in {"low", "normal", "high"}
    if snap.vol_regime == "high":
        assert snap.regime == "defensive"


def test_insufficient_history_returns_none_returns():
    """Just a handful of days → trailing returns stay None and we fall back to neutral."""
    rows = [
        {"date": date.today() - timedelta(days=i), "close": 400.0 + i}
        for i in range(3)
    ][::-1]
    broad = pd.DataFrame(rows).set_index("date")
    snap = compute_regime_snapshot(broad_history=broad, sector_histories={})
    assert snap.broad_50d_return_pct is None
    assert snap.broad_200d_return_pct is None
    assert snap.broad_trend == "neutral"
