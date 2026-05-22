"""Composite scoring: combine sub-factor z-scores → group scores → composite z-score → bucket.

Pulls weights from the active row in factor_weight_versions.

If `user_id`+`account_id` are supplied, the per-account branch also:
- computes target weights from user profile + conviction (see ADR 011),
- writes them back to positions.target_weight_pct (derived cache),
- computes drift, and
- overrides the stored bucket with the held-aware bucket for held tickers.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from ..db.client import get_db
from ..db.repositories import factor_scores as score_repo
from ..db.repositories import positions as position_repo
from ..db.repositories import tickers as ticker_repo
from ..portfolio.target_weights import compute_targets
from ..utils.math import nan_mean
from .compute import compute_features_for_ticker
from .normalize import normalize_subfactors
from .recommend import bucket_for_zscore, confidence_from_factors

log = logging.getLogger(__name__)


def score_universe(
    tickers: list[str],
    *,
    version: dict[str, Any] | None = None,
    held_tickers: set[str] | None = None,
    user_id: UUID | None = None,
    account_id: UUID | None = None,
    offline: bool = False,
) -> dict[str, dict[str, Any]]:
    """Compute and persist factor scores for a list of tickers.

    Tickers are split into stock vs ETF cohorts up-front: ETFs lack stock fundamentals
    (P/E, ROE, etc.) and pooling them into the stock z-score normalization pollutes
    every score. Stocks go through the V/Q/G/M/S/T pipeline below; ETFs go through
    `score_etfs()` (separate Yield/Liquidity/Performance/Risk pipeline, ETF-only cohort).
    Both write into the same `factor_scores` table — ETF rows leave the six stock-score
    columns NULL.

    When `user_id` and `account_id` are provided, the stock branch additionally:
      - computes target weights from user profile + conviction (see ADR 011),
      - writes them back to positions.target_weight_pct (derived cache),
      - computes drift, and
      - overrides the stored bucket with the held-aware bucket for held tickers.
    The ETF branch does not currently apply conviction-derived targets.

    Returns {ticker: score_row_dict}, with `target_weight_pct`, `current_weight_pct`,
    and `drift_pp` populated for held STOCK tickers when account context is provided.
    """
    version = version or score_repo.get_active_weight_version()
    weights = version["weights"] if isinstance(version["weights"], dict) else {}
    held_tickers = held_tickers or set()

    # Split universe into stock vs ETF cohorts so the two normalization pools never mix.
    stock_tickers: list[str] = []
    etf_tickers: list[str] = []
    sector_lookup: dict[str, str | None] = {}
    for ticker in tickers:
        info = ticker_repo.get_ticker(ticker)
        if info and info.get("is_etf"):
            etf_tickers.append(ticker)
        else:
            stock_tickers.append(ticker)
            sector_lookup[ticker] = info.get("sector") if info else None

    out: dict[str, dict[str, Any]] = {}

    # ETF cohort — separate pipeline; no target-weight branch.
    if etf_tickers:
        from .etf import score_etfs  # local import to avoid circular ref
        out.update(score_etfs(etf_tickers, version=version, offline=offline))

    if not stock_tickers:
        return out

    raw_features: dict[str, dict[str, float | None]] = {}
    for ticker in stock_tickers:
        try:
            feats = compute_features_for_ticker(ticker, offline=offline)
        except Exception as exc:  # noqa: BLE001
            log.warning("feature compute failed for %s: %s", ticker, exc)
            feats = {}
        raw_features[ticker] = feats

    normalized = normalize_subfactors(raw_features, sector_lookup)

    scored: dict[str, dict[str, Any]] = {}
    for ticker in stock_tickers:
        scored[ticker] = _composite_score(normalized.get(ticker, {}), weights)

    target_weights: dict[str, float] = {}
    drift_lookup: dict[str, float] = {}
    held_stock_tickers = held_tickers & set(stock_tickers)
    if user_id is not None and account_id is not None and held_stock_tickers:
        held_list = sorted(held_stock_tickers)
        target_weights = compute_targets(user_id, held_list, scored)
        drift_lookup = _compute_drift(account_id, target_weights)
        _persist_target_weights(account_id, target_weights)

    for ticker in stock_tickers:
        score = scored[ticker]
        is_held = ticker in held_tickers
        drift = drift_lookup.get(ticker)
        bucket = bucket_for_zscore(score["composite_zscore"], held=is_held, drift_pp=drift)
        confidence = confidence_from_factors(score)
        row: dict[str, Any] = {
            "ticker": ticker,
            "model_version": version["version_name"],
            **score,
            "recommendation": bucket,
            "confidence": confidence,
            "raw_features": raw_features.get(ticker, {}),
        }
        if is_held:
            row["target_weight_pct"] = target_weights.get(ticker)
            row["drift_pp"] = drift
        try:
            row["id"] = score_repo.insert_factor_score(row)
        except Exception as exc:  # noqa: BLE001
            log.warning("factor_score insert failed for %s: %s", ticker, exc)
        out[ticker] = row
    return out


def _compute_drift(account_id: UUID, target_weights: dict[str, float]) -> dict[str, float]:
    rows = position_repo.compute_account_drift(account_id)
    drift: dict[str, float] = {}
    for r in rows:
        ticker = r["ticker"]
        cur_w = r["current_weight_pct"]
        if cur_w is None or ticker not in target_weights:
            continue
        drift[ticker] = float(cur_w) - target_weights[ticker]
    return drift


def _persist_target_weights(account_id: UUID, target_weights: dict[str, float]) -> None:
    if not target_weights:
        return
    with get_db() as conn, conn.cursor() as cur:
        for ticker, weight in target_weights.items():
            cur.execute(
                "UPDATE positions SET target_weight_pct = %s, updated_at = now() "
                "WHERE account_id = %s AND ticker = %s",
                (weight, str(account_id), ticker),
            )


def apply_held_overlay(
    *,
    user_id: UUID,
    account_id: UUID,
    holdings: list[str],
) -> dict[str, dict[str, Any]]:
    """Refresh target weights + drift for a set of holdings WITHOUT re-scoring them.

    The bug this fixes: `score_universe(holdings)` re-runs the factor pipeline on just
    the held tickers, producing meaningless cross-section z-scores when the held set
    is small (e.g. 8 holdings → all z compressed to ±0.35 → all HOLD). The proper
    universe-wide z-scores already live in `factor_scores` from the nightly universe
    recompute. This helper:
      1. Reads the latest universe-cohort score per holding from `factor_scores`
      2. Calls `compute_targets()` (ADR 011) using those real z-scores
      3. Persists target_weight_pct back to `positions`

    It deliberately does NOT write a new `factor_scores` row — the latest row stays
    the universe-cohort one, and the snapshot endpoint derives the held-aware bucket
    on-the-fly from `composite_zscore × drift`.

    Returns: {ticker: {composite_zscore, target_weight_pct, drift_pp}}
    """
    if not holdings:
        return {}

    scored: dict[str, dict[str, Any]] = {}
    with get_db() as conn, conn.cursor() as cur:
        for ticker in holdings:
            cur.execute(
                """
                SELECT value_score, quality_score, growth_score, momentum_score,
                       sentiment_score, technical_score, composite_score, composite_zscore
                FROM factor_scores
                WHERE ticker = %s
                ORDER BY computed_at DESC
                LIMIT 1
                """,
                (ticker,),
            )
            row = cur.fetchone()
            if not row:
                log.warning("no factor_score for held %s — run factor_scores_recompute first", ticker)
                continue
            scored[ticker] = {k: float(row[k]) if row[k] is not None else None for k in row.keys()}

    if not scored:
        return {}

    target_weights = compute_targets(user_id, sorted(scored.keys()), scored)
    drift_lookup = _compute_drift(account_id, target_weights)
    _persist_target_weights(account_id, target_weights)

    return {
        ticker: {
            "composite_zscore": scored[ticker].get("composite_zscore"),
            "target_weight_pct": target_weights.get(ticker),
            "drift_pp": drift_lookup.get(ticker),
        }
        for ticker in scored
    }


GROUP_TO_SUBFACTORS = {
    "value": ["pe_ttm", "ps_ttm", "pb", "ev_ebitda", "fcf_yield"],
    "quality": ["roe", "roa", "gross_margin", "gross_margin_trend_3yr", "debt_to_equity", "interest_coverage"],
    "growth": ["revenue_growth_ttm", "revenue_cagr_3yr", "eps_growth_ttm", "fcf_growth_ttm"],
    "momentum": ["return_12_1", "price_vs_200ma", "return_6m"],
    "sentiment": ["analyst_eps_revision_90d", "pt_change_90d", "short_interest_trend"],
    "technical": ["rsi_14", "distance_52w_high", "distance_52w_low", "bollinger_position"],
}


def _composite_score(normalized: dict[str, float], weights: dict[str, Any]) -> dict[str, float | None]:
    group_weights = weights.get("groups", {})
    subfactor_weights = weights.get("subfactors", {})
    group_scores: dict[str, float | None] = {}
    # Require >=2 populated sub-factors per group; one data point can't carry a
    # "this is a growth play" claim. Without this, a stock with just
    # revenue_growth_ttm=+10054% (and every other sub-factor null) produced a
    # group z-score of +7.6σ that misled both the user and downstream slot logic.
    MIN_POPULATED_SUBFACTORS = 2
    # Clip the per-group z so a single skewed sub-factor can't drag the group
    # past plausible bounds. Winsorize at ±3σ — anything beyond is noise from
    # thin sector coverage rather than real conviction.
    GROUP_Z_CLIP = 3.0
    for group, subfactors in GROUP_TO_SUBFACTORS.items():
        populated = [sf for sf in subfactors if sf in normalized]
        if len(populated) < MIN_POPULATED_SUBFACTORS:
            group_scores[group] = None
            continue
        sw = subfactor_weights.get(group, {}) if isinstance(subfactor_weights, dict) else {}
        if sw:
            num = 0.0
            denom = 0.0
            for sf in subfactors:
                if sf in normalized and sf in sw:
                    num += normalized[sf] * float(sw[sf])
                    denom += float(sw[sf])
            gs = (num / denom) if denom > 0 else None
        else:
            gs = nan_mean([normalized.get(sf) for sf in subfactors])
        if gs is not None:
            gs = max(-GROUP_Z_CLIP, min(GROUP_Z_CLIP, gs))
        group_scores[group] = gs

    composite = 0.0
    cw = 0.0
    for group, gs in group_scores.items():
        if gs is None:
            continue
        w = float(group_weights.get(group, 0.0))
        composite += gs * w
        cw += w
    composite_score = (composite / cw) if cw > 0 else None
    return {
        "value_score": group_scores.get("value"),
        "quality_score": group_scores.get("quality"),
        "growth_score": group_scores.get("growth"),
        "momentum_score": group_scores.get("momentum"),
        "sentiment_score": group_scores.get("sentiment"),
        "technical_score": group_scores.get("technical"),
        "composite_score": composite_score,
        "composite_zscore": composite_score,  # already a weighted z-score
    }
