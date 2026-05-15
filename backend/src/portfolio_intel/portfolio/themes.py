"""Constants for ADR 011 rev 5: role bases, horizon multipliers, theme priors.

Single source of truth for the multiplicative target-weight formula. Numbers
match the ADR exactly; any tuning here must update the ADR table in the same
commit.
"""

from __future__ import annotations

from typing import Literal

Role = Literal["broad_etf", "sector_etf", "mega", "large", "mid", "small"]
RoleClass = Literal["broad_etf", "sector_etf", "individual"]
Horizon = Literal["short", "medium", "long"]


BROAD_ETFS: frozenset[str] = frozenset(
    {"VTI", "VOO", "VT", "SPY", "IVV", "VXUS", "BND", "AGG", "VEA", "VWO"}
)


# Role base at risk_tolerance=1 and rt=10. Linear interpolation between.
ROLE_BASE_RT1: dict[Role, float] = {
    "broad_etf": 50.0,
    "sector_etf": 8.0,
    "mega": 3.0,
    "large": 2.0,
    "mid": 1.0,
    "small": 0.5,
}
ROLE_BASE_RT10: dict[Role, float] = {
    "broad_etf": 12.0,
    "sector_etf": 15.0,
    "mega": 7.0,
    "large": 8.0,
    "mid": 6.0,
    "small": 4.5,
}


HORIZON_MULT: dict[RoleClass, dict[Horizon, float]] = {
    "broad_etf": {"short": 0.50, "medium": 1.00, "long": 1.30},
    "sector_etf": {"short": 1.10, "medium": 1.00, "long": 1.00},
    "individual": {"short": 1.20, "medium": 1.00, "long": 0.95},
}


# PM-style priors: maturity / clarity of theme.
SYSTEM_THEME_BASELINES: dict[str, float] = {
    "ai/tech": 1.30,
    "semis": 1.30,
    "defense": 1.25,
    "biotech": 1.20,
    "space": 1.20,
    "nuclear": 1.20,
    "esg": 1.15,
    "healthcare": 1.15,
    "crypto": 1.10,
    "quantum": 1.10,
    "energy": 1.10,
    "finance": 1.10,
    "industrial": 1.10,
    "sports": 1.05,
    "consumer": 1.05,
    "real_estate": 1.05,
    "broad": 1.00,
}


# v0 themes the user can express conviction on. Anything not in this set is
# treated as "unclassified" → baseline 1.0, user_conviction default 1.0.
KNOWN_THEMES: frozenset[str] = frozenset(SYSTEM_THEME_BASELINES.keys())


def role_for(*, is_etf: bool, ticker: str, market_cap_bucket: str | None) -> Role:
    """Assign a role per ADR 011 rev 5 rules.

    BROAD_ETFS are the explicit allow-list of broad-market and aggregate-bond ETFs;
    everything else marked is_etf is treated as a sector/thematic ETF.
    Non-ETFs fall through to the market_cap_bucket; small and micro collapse to `small`.
    Unknown bucket defaults to `large` (the most common case for promoted tickers).
    """
    if is_etf:
        return "broad_etf" if ticker.upper() in BROAD_ETFS else "sector_etf"
    bucket = (market_cap_bucket or "").lower()
    if bucket == "mega":
        return "mega"
    if bucket == "mid":
        return "mid"
    if bucket in {"small", "micro"}:
        return "small"
    return "large"


def role_class(role: Role) -> RoleClass:
    if role == "broad_etf":
        return "broad_etf"
    if role == "sector_etf":
        return "sector_etf"
    return "individual"


def role_base(role: Role, risk_tolerance: int) -> float:
    """Linear interpolation between rt=1 and rt=10 endpoints."""
    rt = max(1, min(10, int(risk_tolerance)))
    t = (rt - 1) / 9.0
    return ROLE_BASE_RT1[role] + t * (ROLE_BASE_RT10[role] - ROLE_BASE_RT1[role])


def horizon_mult(role: Role, horizon: str) -> float:
    h: Horizon = horizon if horizon in ("short", "medium", "long") else "medium"  # type: ignore[assignment]
    return HORIZON_MULT[role_class(role)][h]
