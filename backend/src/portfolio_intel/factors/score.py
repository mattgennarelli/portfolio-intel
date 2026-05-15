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

    When `user_id` and `account_id` are provided, targets/drift are computed
    against the user profile and held positions in that account, the held-aware
    bucket replaces the universe bucket for held tickers, and the derived
    target_weight_pct is written back to `positions`.

    Returns {ticker: score_row_dict}, with `target_weight_pct`, `current_weight_pct`,
    and `drift_pp` populated for held tickers when account context is provided.
    """
    version = version or score_repo.get_active_weight_version()
    weights = version["weights"] if isinstance(version["weights"], dict) else {}
    held_tickers = held_tickers or set()

    raw_features: dict[str, dict[str, float | None]] = {}
    sector_lookup: dict[str, str | None] = {}
    for ticker in tickers:
        try:
            feats = compute_features_for_ticker(ticker, offline=offline)
        except Exception as exc:  # noqa: BLE001
            log.warning("feature compute failed for %s: %s", ticker, exc)
            feats = {}
        raw_features[ticker] = feats
        info = ticker_repo.get_ticker(ticker)
        sector_lookup[ticker] = info.get("sector") if info else None

    normalized = normalize_subfactors(raw_features, sector_lookup)

    scored: dict[str, dict[str, Any]] = {}
    for ticker in tickers:
        scored[ticker] = _composite_score(normalized.get(ticker, {}), weights)

    target_weights: dict[str, float] = {}
    drift_lookup: dict[str, float] = {}
    if user_id is not None and account_id is not None and held_tickers:
        held_list = sorted(held_tickers)
        target_weights = compute_targets(user_id, held_list, scored)
        drift_lookup = _compute_drift(account_id, target_weights)
        _persist_target_weights(account_id, target_weights)

    out: dict[str, dict[str, Any]] = {}
    for ticker in tickers:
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
    for group, subfactors in GROUP_TO_SUBFACTORS.items():
        sw = subfactor_weights.get(group, {}) if isinstance(subfactor_weights, dict) else {}
        if sw:
            num = 0.0
            denom = 0.0
            for sf in subfactors:
                if sf in normalized and sf in sw:
                    num += normalized[sf] * float(sw[sf])
                    denom += float(sw[sf])
            group_scores[group] = (num / denom) if denom > 0 else None
        else:
            group_scores[group] = nan_mean([normalized.get(sf) for sf in subfactors])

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
