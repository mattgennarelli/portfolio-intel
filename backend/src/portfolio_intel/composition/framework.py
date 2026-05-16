"""`(profile, regime) → CompositionSpec`.

Deterministic composer. No DB, no LLM. Pure function of inputs so that:
  - tests can drive it with synthetic profiles + regimes,
  - downstream layers can rely on the same shape regardless of upstream state.

A ``CompositionSpec`` is a list of slots that together describe the desired
"shape" of the portfolio:

  - ``broad_core``:      a single broad-market ETF holding (e.g. VTI)
  - ``sector_growth``:   sector ETF picks weighted to regime tailwinds
  - ``individual_core``: individual large-cap stock picks
  - ``individual_upside``: high-conviction speculative growth
  - ``defensive``:       low-vol / dividend / capital-preservation slot
  - ``cash``:            unallocated dry powder

The slots sum to 100. The slot-filling layer fills each with candidates from
the universe; the diff engine compares the resulting model portfolio against
the user's current holdings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..regime.signals import RegimeSnapshot, default_regime_snapshot


# ---------------------------------------------------------------------------
# Tunables — these are the levers a real PM would dial. The values below are
# the v0 defaults from docs/pm-advisor-redesign.md decision #6 and tuned for
# the three regime states.
# ---------------------------------------------------------------------------

# Default blank-slate (no profile) allocation. Sums to 100.
_DEFAULTS = {
    "broad_core": 60.0,
    "sector_growth": 25.0,
    "individual_core": 0.0,
    "individual_upside": 0.0,
    "defensive": 5.0,
    "cash": 10.0,
}

# Number of distinct tickers we want filled in each kind.
DEFAULT_SLOT_PICKS: dict[str, int] = {
    "broad_core": 1,
    "sector_growth": 3,
    "individual_core": 4,
    "individual_upside": 3,
    "defensive": 2,
    "cash": 0,
}

# Risk tolerance reshapes the default. rt=1 (very conservative) shifts toward
# broad + cash + defensive; rt=10 (very aggressive) shifts into individual
# stocks and sector tilts.
#
# Each entry: (broad, sector, ind_core, ind_upside, defensive, cash)
_RT_PROFILES: dict[int, tuple[float, float, float, float, float, float]] = {
    1:  (75.0,  5.0,  0.0,  0.0, 10.0, 10.0),
    2:  (72.0, 10.0,  0.0,  0.0,  8.0, 10.0),
    3:  (68.0, 15.0,  0.0,  0.0,  7.0, 10.0),
    4:  (65.0, 20.0,  0.0,  0.0,  5.0, 10.0),
    5:  (60.0, 25.0,  0.0,  0.0,  5.0, 10.0),  # matches _DEFAULTS
    6:  (55.0, 25.0,  5.0,  0.0,  5.0, 10.0),
    7:  (50.0, 25.0, 10.0,  0.0,  5.0, 10.0),
    8:  (45.0, 25.0, 15.0,  5.0,  3.0,  7.0),
    9:  (40.0, 25.0, 18.0,  8.0,  2.0,  7.0),
    10: (35.0, 25.0, 20.0, 12.0,  2.0,  6.0),
}

# Regime-shift overlays (in pp). Applied additively then re-normalized to 100.
_REGIME_SHIFTS: dict[str, dict[str, float]] = {
    "risk_on":   {"broad_core": -3.0, "sector_growth": +3.0, "individual_upside": +2.0, "cash": -2.0},
    "neutral":   {},
    "defensive": {"broad_core": -5.0, "sector_growth": -5.0, "defensive": +5.0, "cash": +5.0},
}

# Horizon overlays. Long horizon favors equity; short horizon adds cash.
_HORIZON_SHIFTS: dict[str, dict[str, float]] = {
    "short":  {"cash": +5.0, "broad_core": -3.0, "individual_upside": -2.0},
    "medium": {},
    "long":   {"cash": -3.0, "broad_core": +1.0, "individual_upside": +2.0},
}

# Themes amplify the sector_growth slot count (more themes → more sector picks)
# but do NOT change the weight allocation — that stays driven by RT + regime.
_MAX_SECTOR_PICKS = 5
_MIN_SECTOR_PICKS = 2


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Slot:
    """One band of the model portfolio.

    Args:
        kind: stable identifier — drives slot-filling category lookup.
        target_weight_pct: percent of total portfolio.
        picks_wanted: number of distinct tickers slot-filling should surface.
        sector_hint: when non-None, slot-filling should prefer this sector
            (e.g. for the sector_growth slot we steer toward top-momentum sectors).
        label: short human-readable name for the UI.
        rationale: short reason this slot exists at this weight (for transparency).
    """

    kind: str
    target_weight_pct: float
    picks_wanted: int
    sector_hint: str | None = None
    label: str = ""
    rationale: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "target_weight_pct": self.target_weight_pct,
            "picks_wanted": self.picks_wanted,
            "sector_hint": self.sector_hint,
            "label": self.label,
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class CompositionSpec:
    """The "shape" of a portfolio — slots + cash + provenance."""

    slots: tuple[Slot, ...]
    cash_pct: float
    regime_label: str
    risk_tolerance: int
    horizon: str
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slots": [s.to_dict() for s in self.slots],
            "cash_pct": self.cash_pct,
            "regime_label": self.regime_label,
            "risk_tolerance": self.risk_tolerance,
            "horizon": self.horizon,
            "notes": list(self.notes),
        }

    def total_weight(self) -> float:
        """Sum of slot weights (including the cash slot). Should be 100 ± rounding."""
        return round(sum(s.target_weight_pct for s in self.slots), 2)


# ---------------------------------------------------------------------------
# Composer
# ---------------------------------------------------------------------------


def blank_profile_default() -> dict[str, Any]:
    """Sensible defaults used when no profile or partial profile is provided."""
    return {
        "risk_tolerance": 5,
        "time_horizon": "medium",
        "themes": {},
        "constraints": [],
    }


def _clamp_rt(rt: Any) -> int:
    try:
        x = int(rt)
    except (TypeError, ValueError):
        return 5
    return max(1, min(10, x))


def _normalize_horizon(h: Any) -> str:
    s = str(h or "").lower()
    if s in {"short", "medium", "long"}:
        return s
    return "medium"


def _apply_shifts(base: dict[str, float], shifts: dict[str, float]) -> dict[str, float]:
    """Additive shifts, then re-normalize to 100 by scaling all positive entries."""
    out = dict(base)
    for k, dv in shifts.items():
        out[k] = max(0.0, out.get(k, 0.0) + dv)
    total = sum(out.values())
    if total <= 0:
        return dict(base)
    scale = 100.0 / total
    return {k: v * scale for k, v in out.items()}


def _sector_picks_count(num_themes: int, num_top_sectors: int) -> int:
    """How many distinct sector ETFs to surface.

    Default 3, up to 5 if user has several themes or many top-bucket sectors.
    Bottom-bounded at 2 so the slot has at least a couple options to choose from.
    """
    base = 3
    if num_themes >= 3 or num_top_sectors >= 4:
        base = 4
    if num_themes >= 5 or num_top_sectors >= 5:
        base = 5
    return max(_MIN_SECTOR_PICKS, min(_MAX_SECTOR_PICKS, base))


def _select_sector_hints(
    regime: RegimeSnapshot,
    user_themes: dict[str, float],
    excluded_sectors: set[str],
    n: int,
) -> list[str | None]:
    """Choose up to ``n`` sector hints for the sector_growth slot.

    Order:
      1. User-themed sectors that have top-bucket momentum (themes × regime tailwind)
      2. Top-bucket regime sectors (regime-only)
      3. None placeholders if we can't fill from sectors

    Excludes sectors the user has constrained out.
    """
    user_theme_set = {str(k).lower() for k in (user_themes or {}).keys()}
    # Crude mapping from user theme keys → GICS sector names where we have one.
    theme_to_sector = {
        "ai/tech": "Information Technology",
        "semis": "Information Technology",
        "biotech": "Health Care",
        "healthcare": "Health Care",
        "defense": "Industrials",
        "energy": "Energy",
        "nuclear": "Utilities",
        "finance": "Financials",
        "industrial": "Industrials",
        "consumer": "Consumer Discretionary",
        "real_estate": "Real Estate",
    }
    user_sector_hints: list[str] = []
    for k in user_theme_set:
        s = theme_to_sector.get(k)
        if s and s not in user_sector_hints and s not in excluded_sectors:
            user_sector_hints.append(s)

    top_sectors_in_regime = [s.sector for s in regime.sectors if s.bucket == "top" and s.sector not in excluded_sectors]
    mid_sectors_in_regime = [s.sector for s in regime.sectors if s.bucket == "mid" and s.sector not in excluded_sectors]

    picked: list[str | None] = []
    # 1. Themed + top momentum
    for s in user_sector_hints:
        if s in top_sectors_in_regime and s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    # 2. Top momentum (regardless of theme)
    for s in top_sectors_in_regime:
        if s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    # 3. Mid momentum (avoid known-bottom sectors)
    for s in mid_sectors_in_regime:
        if s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    # 4. None placeholders so the slot count matches even if regime data is thin
    while len(picked) < n:
        picked.append(None)
    return picked


def _regime_rationale(regime: RegimeSnapshot) -> str:
    if regime.regime == "risk_on":
        return f"risk-on regime (broad {regime.broad_trend}, vol {regime.vol_regime})"
    if regime.regime == "defensive":
        return f"defensive regime (broad {regime.broad_trend}, vol {regime.vol_regime})"
    return f"neutral regime (broad {regime.broad_trend}, vol {regime.vol_regime})"


def compose(
    *,
    profile: dict[str, Any] | None = None,
    regime: RegimeSnapshot | None = None,
) -> CompositionSpec:
    """Produce a ``CompositionSpec`` from a profile and a regime snapshot.

    Args:
        profile: ``user_profiles`` row, or None for blank-slate defaults.
        regime: regime snapshot; if None, a neutral default is used.

    Returns:
        CompositionSpec with slots summing to 100 (within rounding tolerance).
    """
    profile = profile or blank_profile_default()
    regime = regime or default_regime_snapshot()

    rt = _clamp_rt(profile.get("risk_tolerance"))
    horizon = _normalize_horizon(profile.get("time_horizon"))
    user_themes = profile.get("themes") or {}
    constraints = profile.get("constraints") or []
    excluded_sectors = {str(s) for s in constraints if isinstance(s, str)}

    # Start from the rt profile, apply regime + horizon shifts.
    profile_row = _RT_PROFILES.get(rt, _RT_PROFILES[5])
    base = {
        "broad_core": profile_row[0],
        "sector_growth": profile_row[1],
        "individual_core": profile_row[2],
        "individual_upside": profile_row[3],
        "defensive": profile_row[4],
        "cash": profile_row[5],
    }
    after_regime = _apply_shifts(base, _REGIME_SHIFTS.get(regime.regime, {}))
    after_horizon = _apply_shifts(after_regime, _HORIZON_SHIFTS.get(horizon, {}))
    weights = {k: round(v, 2) for k, v in after_horizon.items()}

    # Sector slot picks count and hints
    num_themes = len(user_themes)
    num_top = sum(1 for s in regime.sectors if s.bucket == "top")
    picks = dict(DEFAULT_SLOT_PICKS)
    picks["sector_growth"] = _sector_picks_count(num_themes, num_top)

    # Build slots in stable order.
    slots: list[Slot] = []
    regime_rationale = _regime_rationale(regime)

    if weights["broad_core"] > 0:
        slots.append(Slot(
            kind="broad_core",
            target_weight_pct=weights["broad_core"],
            picks_wanted=picks["broad_core"],
            sector_hint=None,
            label="Core broad-market ETF",
            rationale=f"foundational equity exposure for risk tolerance {rt}",
        ))

    if weights["sector_growth"] > 0:
        hints = _select_sector_hints(regime, user_themes, excluded_sectors, picks["sector_growth"])
        # One slot per sector hint at equal split. None hints surface as
        # "no specific sector" so slot-filling can fall back to overall sector
        # ETFs by momentum.
        per_sector_weight = round(weights["sector_growth"] / max(1, len(hints)), 2)
        for hint in hints:
            slots.append(Slot(
                kind="sector_growth",
                target_weight_pct=per_sector_weight,
                picks_wanted=1,
                sector_hint=hint,
                label=f"Sector ETF — {hint}" if hint else "Sector ETF",
                rationale=f"sector tilt via {regime_rationale}",
            ))

    if weights["individual_core"] > 0:
        slots.append(Slot(
            kind="individual_core",
            target_weight_pct=weights["individual_core"],
            picks_wanted=picks["individual_core"],
            sector_hint=None,
            label="Individual large-cap stocks",
            rationale=f"single-name exposure scaled to risk tolerance {rt}",
        ))

    if weights["individual_upside"] > 0:
        slots.append(Slot(
            kind="individual_upside",
            target_weight_pct=weights["individual_upside"],
            picks_wanted=picks["individual_upside"],
            sector_hint=None,
            label="Upside / high-conviction speculative",
            rationale="capacity for asymmetric individual-name bets",
        ))

    if weights["defensive"] > 0:
        slots.append(Slot(
            kind="defensive",
            target_weight_pct=weights["defensive"],
            picks_wanted=picks["defensive"],
            sector_hint=None,
            label="Defensive sleeve",
            rationale="capital preservation / low-vol / dividend tilt",
        ))

    cash_pct = weights["cash"]
    slots.append(Slot(
        kind="cash",
        target_weight_pct=cash_pct,
        picks_wanted=0,
        sector_hint=None,
        label="Cash",
        rationale="dry powder for tactical deployment",
    ))

    # Defensive rebalance to ensure slots sum to exactly 100 within rounding.
    total = sum(s.target_weight_pct for s in slots)
    if abs(total - 100.0) > 0.05 and total > 0:
        scale = 100.0 / total
        slots = tuple(
            Slot(
                kind=s.kind,
                target_weight_pct=round(s.target_weight_pct * scale, 2),
                picks_wanted=s.picks_wanted,
                sector_hint=s.sector_hint,
                label=s.label,
                rationale=s.rationale,
            )
            for s in slots
        )
    else:
        slots = tuple(slots)

    notes_extra: list[str] = []
    if excluded_sectors:
        notes_extra.append(f"excluded sectors: {sorted(excluded_sectors)}")
    if not regime.sectors:
        notes_extra.append("regime has no sector data — sector hints will be None")

    return CompositionSpec(
        slots=slots,
        cash_pct=cash_pct,
        regime_label=regime.regime,
        risk_tolerance=rt,
        horizon=horizon,
        notes=tuple([regime_rationale, *notes_extra]),
    )
