"""Compute target weights per ADR 011 rev 5.

Absolute (not normalized) target per ticker:

    target = role_base(rt) × horizon_mult(role) × conviction_mult(z, rt) × theme_mult(ticker)

No cross-position normalization. Sum can be < 100% (cash headroom) or > 100%
(over-allocated → user must rotate). Caps are soft and surface as overflow.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from ..db.repositories import tickers as ticker_repo
from ..db.repositories import user_profiles as profile_repo
from .themes import (
    SYSTEM_THEME_BASELINES,
    horizon_mult,
    role_base,
    role_for,
)


DEFAULT_RISK_TOLERANCE = 5
DEFAULT_HORIZON = "medium"
DEFAULT_MAX_SINGLE_PCT = 25.0
DEFAULT_MAX_ETF_PCT = 50.0
DEFAULT_MAX_SECTOR_PCT = 40.0

# Conviction band: 0.15 at rt=1, ~0.25 at rt=10. Asymmetric clamp prevents
# catastrophic over/under-weight on a single outlier z.
CONVICTION_CLAMP_LO = 0.5
CONVICTION_CLAMP_HI = 1.8

# Theme multiplier per-theme clamp. Floor 1.0 means user conviction never
# *reduces* a per-theme tilt below the system baseline (themes are tilts, not
# exclusion lists — see ADR 011).
THEME_CLAMP_LO = 1.0
THEME_CLAMP_HI = 1.6


def compute_targets(
    user_id: UUID,
    tickers: list[str],
    scored: dict[str, dict[str, Any]],
) -> dict[str, float]:
    """Compute absolute target_weight_pct for each held ticker.

    Args:
        user_id: owner of the profile and ticker overrides.
        tickers: held tickers in this account.
        scored: {ticker: score_row} containing composite_zscore for each.

    Returns:
        {ticker: target_weight_pct}. Sums need not equal 100; overflow vs cash
        headroom is the rebalancing signal.
    """
    if not tickers:
        return {}

    profile = profile_repo.get_profile(user_id) or {}
    risk_tolerance = int(profile.get("risk_tolerance") or DEFAULT_RISK_TOLERANCE)
    horizon = str(profile.get("time_horizon") or DEFAULT_HORIZON).lower()
    max_single = float(profile.get("max_single_position_pct") or DEFAULT_MAX_SINGLE_PCT)
    max_etf = float(profile.get("max_etf_position_pct") or DEFAULT_MAX_ETF_PCT)
    max_sector = float(profile.get("max_sector_pct") or DEFAULT_MAX_SECTOR_PCT)
    user_themes: dict[str, float] = profile.get("themes") or {}
    band = 0.15 + 0.10 * (risk_tolerance - 1) / 9.0

    info_lookup: dict[str, dict[str, Any] | None] = {t: ticker_repo.get_ticker(t) for t in tickers}

    final: dict[str, float] = {}
    sector_lookup: dict[str, str | None] = {}

    for ticker in tickers:
        info = info_lookup.get(ticker) or {}
        sector_lookup[ticker] = info.get("sector")

        override = profile_repo.get_overrides(user_id, ticker)
        if override and override.get("position_size_override") is not None:
            final[ticker] = round(float(override["position_size_override"]), 2)
            continue

        is_etf = bool(info.get("is_etf"))
        bucket = info.get("market_cap_bucket")
        role = role_for(is_etf=is_etf, ticker=ticker, market_cap_bucket=bucket)

        z = scored.get(ticker, {}).get("composite_zscore")
        z = float(z) if z is not None else 0.0
        conviction = _clamp(1.0 + band * z, CONVICTION_CLAMP_LO, CONVICTION_CLAMP_HI)

        theme_weights = _theme_weights_for(ticker, override, info)
        theme_mult = _theme_multiplier(theme_weights, user_themes)

        base = role_base(role, risk_tolerance)
        hmult = horizon_mult(role, horizon)
        raw = base * hmult * conviction * theme_mult

        cap = max_etf if is_etf else max_single
        final[ticker] = min(raw, cap)

    final = _apply_sector_caps(final, sector_lookup, max_sector)
    return {t: round(w, 2) for t, w in final.items()}


def _theme_weights_for(
    ticker: str,
    override: dict[str, Any] | None,
    info: dict[str, Any],
) -> dict[str, float]:
    """User override > cached classification > {'broad': 1.0} fallback."""
    if override and override.get("theme_weights"):
        return _coerce_weights(override["theme_weights"])
    if info.get("theme_weights"):
        return _coerce_weights(info["theme_weights"])
    return {"broad": 1.0}


def _coerce_weights(raw: Any) -> dict[str, float]:
    if not isinstance(raw, dict):
        return {"broad": 1.0}
    out: dict[str, float] = {}
    for k, v in raw.items():
        try:
            out[str(k).lower()] = float(v)
        except (TypeError, ValueError):
            continue
    total = sum(out.values())
    if total <= 0:
        return {"broad": 1.0}
    return {k: v / total for k, v in out.items()}


def _theme_multiplier(
    ticker_themes: dict[str, float],
    user_themes: dict[str, float],
) -> float:
    """Proportional two-layer tilt: Σ share × clamp(system_base × user_conviction)."""
    total = 0.0
    for theme, share in ticker_themes.items():
        sys_base = SYSTEM_THEME_BASELINES.get(theme, 1.0)
        user_conv = float(user_themes.get(theme, 1.0))
        tilt = _clamp(sys_base * user_conv, THEME_CLAMP_LO, THEME_CLAMP_HI)
        total += share * tilt
    return total if total > 0 else 1.0


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _apply_sector_caps(
    weights: dict[str, float],
    sector_lookup: dict[str, str | None],
    max_sector: float,
) -> dict[str, float]:
    """Scale down all members of an over-cap sector proportionally."""
    by_sector: dict[str, list[str]] = {}
    for t, sector in sector_lookup.items():
        if t not in weights or not sector:
            continue
        by_sector.setdefault(sector, []).append(t)
    out = dict(weights)
    for members in by_sector.values():
        total = sum(out[t] for t in members)
        if total > max_sector and total > 0:
            scale = max_sector / total
            for t in members:
                out[t] *= scale
    return out
