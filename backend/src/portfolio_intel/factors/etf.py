"""ETF scoring — separate pipeline from stocks.

ETFs are evaluated on different subfactors (cost/yield, liquidity, performance, risk)
and z-scored against an ETF-only cohort. Mixing ETFs into the stock cohort produces
garbage scores (an ETF's P/E is a weighted average of its holdings — meaningless as a
mispricing signal), so this lives apart.

Subfactors:
  Yield      → yield (higher is better)
  Liquidity  → aum, avg_dollar_volume (higher is better)
  Performance→ three_year_avg_return, return_12_1 (higher is better)
  Risk       → volatility_1y, max_drawdown_1y (lower is better; max_dd is signed negative)
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

from ..data.yfinance_client import YFinanceClient
from ..db.repositories import factor_scores as score_repo
from ..db.repositories import fundamentals as fund_repo
from ..db.repositories import prices as price_repo
from ..utils.math import winsorize, zscore
from .momentum import _close_series  # noqa: WPS437 — internal helper, intentional reuse
from .recommend import bucket_for_zscore

log = logging.getLogger(__name__)


ETF_GROUP_TO_SUBFACTORS: dict[str, list[str]] = {
    "yield": ["dividend_yield"],
    "liquidity": ["aum", "avg_dollar_volume"],
    "performance": ["three_year_avg_return", "return_12_1"],
    "risk": ["volatility_1y", "max_drawdown_1y"],
}

# Lower-is-better in the raw sense — z-scores get sign-flipped so positive z always = better.
ETF_LOWER_IS_BETTER = {"volatility_1y", "max_drawdown_1y"}


def compute_etf_features(
    ticker: str,
    *,
    yf_client: YFinanceClient | None = None,
    history: pd.DataFrame | None = None,
    fundamentals: dict[str, Any] | None = None,
    offline: bool = False,
) -> dict[str, float | None]:
    """Compute per-ticker ETF subfactor features."""
    if fundamentals is None:
        fundamentals = fund_repo.get_latest(ticker)
        if fundamentals is None and not offline:
            fundamentals = (yf_client or YFinanceClient()).get_etf_fundamentals(ticker)
    fundamentals = fundamentals or {}

    if history is None:
        since = date.today() - timedelta(days=420)
        history = price_repo.get_history(ticker, since=since)
        if (history is None or history.empty) and not offline:
            history = (yf_client or YFinanceClient()).get_history(ticker, since=since)

    feats: dict[str, float | None] = {
        "dividend_yield": _f(fundamentals.get("yield")),
        "aum": _f(fundamentals.get("total_assets")),
        "avg_dollar_volume": _f(fundamentals.get("avg_dollar_volume")),
        "three_year_avg_return": _f(fundamentals.get("three_year_avg_return")),
        "return_12_1": _return_12_1(history),
        "volatility_1y": _volatility_1y(history),
        "max_drawdown_1y": _max_drawdown_1y(history),
    }
    return feats


def normalize_etf_features(
    features_by_ticker: dict[str, dict[str, float | None]],
) -> dict[str, dict[str, float]]:
    """Single-cohort z-score normalization (no sector buckets — ETFs share one pool).

    Future: bucket by Morningstar category once we have ≥20 ETFs per category.
    """
    tickers = sorted(features_by_ticker.keys())
    if len(tickers) < 2:
        return {t: {} for t in tickers}
    sf_names = sorted({f for feats in features_by_ticker.values() for f in feats.keys()})
    out: dict[str, dict[str, float]] = {t: {} for t in tickers}
    for sf in sf_names:
        raw = [features_by_ticker[t].get(sf) for t in tickers]
        arr = np.asarray([v if v is not None else np.nan for v in raw], dtype=float)
        valid = (~np.isnan(arr)).sum()
        if valid < 2:
            continue
        winz = winsorize(arr.tolist(), 0.01, 0.99)
        zs = zscore(winz.tolist())
        if sf in ETF_LOWER_IS_BETTER:
            zs = -zs
        for t, z in zip(tickers, zs):
            if not np.isnan(z):
                out[t][sf] = float(z)
    return out


def composite_etf_score(normalized: dict[str, float]) -> dict[str, float | None]:
    """Equal-weight group means → equal-weight composite. v0; weights can become tunable later."""
    group_scores: dict[str, float | None] = {}
    for group, sfs in ETF_GROUP_TO_SUBFACTORS.items():
        vals = [normalized[sf] for sf in sfs if sf in normalized]
        group_scores[group] = float(np.mean(vals)) if vals else None
    valid_groups = [g for g in group_scores.values() if g is not None]
    composite = float(np.mean(valid_groups)) if valid_groups else None
    return {
        "yield_score": group_scores.get("yield"),
        "liquidity_score": group_scores.get("liquidity"),
        "performance_score": group_scores.get("performance"),
        "risk_score": group_scores.get("risk"),
        "composite_zscore": composite,
        "composite_score": composite,
    }


def score_etfs(
    tickers: list[str],
    *,
    version: dict[str, Any] | None = None,
    offline: bool = False,
) -> dict[str, dict[str, Any]]:
    """Compute, normalize, and persist ETF factor scores for a list of ETF tickers.

    ETFs are pooled into a single cohort for z-scoring — never mixed with stocks.
    Group scores are stored under raw_features._etf_groups so the same factor_scores
    table can host both stock and ETF rows (the 6 stock score columns stay null for ETFs).
    """
    version = version or score_repo.get_active_weight_version()

    features_by_ticker: dict[str, dict[str, float | None]] = {}
    for ticker in tickers:
        try:
            features_by_ticker[ticker] = compute_etf_features(ticker, offline=offline)
        except Exception as exc:  # noqa: BLE001
            log.warning("etf feature compute failed for %s: %s", ticker, exc, exc_info=True)
            features_by_ticker[ticker] = {}

    normalized = normalize_etf_features(features_by_ticker)

    out: dict[str, dict[str, Any]] = {}
    for ticker in tickers:
        score = composite_etf_score(normalized.get(ticker, {}))
        z = score["composite_zscore"]
        bucket = bucket_for_zscore(z, held=False)
        confidence = _etf_confidence(score)
        raw_for_persist = {
            **{k: v for k, v in features_by_ticker[ticker].items() if v is not None},
            "_etf_groups": {
                "yield": score["yield_score"],
                "liquidity": score["liquidity_score"],
                "performance": score["performance_score"],
                "risk": score["risk_score"],
            },
        }
        row: dict[str, Any] = {
            "ticker": ticker,
            "model_version": version["version_name"],
            "value_score": None,
            "quality_score": None,
            "growth_score": None,
            "momentum_score": None,
            "sentiment_score": None,
            "technical_score": None,
            "composite_score": score["composite_score"],
            "composite_zscore": score["composite_zscore"],
            "recommendation": bucket,
            "confidence": confidence,
            "raw_features": raw_for_persist,
        }
        try:
            row["id"] = score_repo.insert_factor_score(row)
        except Exception as exc:  # noqa: BLE001
            log.warning("etf factor_score insert failed for %s: %s", ticker, exc)
        out[ticker] = row
    return out


def _etf_confidence(score: dict[str, float | None]) -> float:
    """Crude confidence: magnitude of composite + agreement across non-null groups."""
    composite = score.get("composite_zscore") or 0.0
    magnitude = min(abs(composite) / 2.0, 1.0)
    groups = [
        score.get(k)
        for k in ("yield_score", "liquidity_score", "performance_score", "risk_score")
        if score.get(k) is not None
    ]
    if not groups:
        return 0.0
    if composite >= 0:
        agreement = sum(1 for g in groups if g >= 0) / len(groups)
    else:
        agreement = sum(1 for g in groups if g <= 0) / len(groups)
    return round(0.5 * magnitude + 0.5 * agreement, 3)


def _f(v: Any) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(f) else f


def _return_12_1(history: pd.DataFrame | None) -> float | None:
    if history is None or history.empty:
        return None
    closes = _close_series(history)
    if closes is None or len(closes) < 252:
        return None
    end_idx = -22
    start_idx = -252 - 22 if len(closes) >= 274 else 0
    if abs(start_idx) > len(closes):
        return None
    end_p = closes.iloc[end_idx]
    start_p = closes.iloc[start_idx]
    if start_p <= 0:
        return None
    return float(end_p / start_p - 1.0)


def _volatility_1y(history: pd.DataFrame | None) -> float | None:
    if history is None or history.empty:
        return None
    closes = _close_series(history)
    if closes is None or len(closes) < 60:
        return None
    rets = closes.pct_change().dropna().tail(252)
    if len(rets) < 60:
        return None
    return float(rets.std() * np.sqrt(252))


def _max_drawdown_1y(history: pd.DataFrame | None) -> float | None:
    if history is None or history.empty:
        return None
    closes = _close_series(history)
    if closes is None or len(closes) < 60:
        return None
    window = closes.tail(252)
    running_max = window.cummax()
    drawdown = (window / running_max - 1.0)
    return float(drawdown.min())
