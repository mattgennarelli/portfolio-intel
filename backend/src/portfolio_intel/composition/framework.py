"""IPS-driven composition v2: `(profile, regime) → CompositionSpec`.

Replaces the v1 lookup-table-by-risk-tolerance with an Investment Policy
Statement (IPS) plus a deterministic, RT-weighted residual.

Inputs (profile fields):
  cash_floor_pct        — minimum cash position; never recommend below
  broad_anchor_pct      — required broad-market ETF floor
  defensive_floor_pct   — required low-vol / dividend ETF floor
  max_single_position_pct, max_sector_pct
  risk_tolerance (1-10), themes, excluded_sectors (a.k.a. `constraints`)

Algorithm:
  1. Floors are honored absolutely: cash_floor + broad_anchor + defensive_floor.
  2. Residual = 100 - floor_total is split across core / upside / sector by RT:

       core_share   = max(0.30, 0.70 - 0.05·RT)
       upside_share = min(0.55, 0.05 + 0.05·RT)
       sector_share = 1 - core_share - upside_share

     RT=1   →  65 / 10 / 25
     RT=5   →  45 / 30 / 25
     RT=10  →  30 / 55 / 15

  3. Within each category, slot count is fixed (4 core, 3 upside, 3-5 sector).
  4. Per-pick weight is clamped at max_single_position_pct. Excess spills back
     to the broad anchor (or to cash if there's no broad anchor).
  5. Regime only steers WHICH sectors fill the sector_growth slot. The weights
     themselves do NOT drift with the wind — IPS is your stated policy.

Why no lookup table: hard-coded RT profiles are arbitrary. Every weight on
screen should either come from your IPS (you said so) or from the data (signal
strength). Anything else is the model pretending to know more than it does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..regime.signals import RegimeSnapshot, default_regime_snapshot


DEFAULT_SLOT_PICKS: dict[str, int] = {
    "broad_core": 1,
    "sector_growth": 3,
    "individual_core": 4,
    "individual_upside": 3,
    "defensive": 2,
    "cash": 0,
}

_MAX_SECTOR_PICKS = 5
_MIN_SECTOR_PICKS = 2

# Defaults for IPS floors when the profile hasn't been filled in.
_DEFAULT_CASH_FLOOR_PCT = 0.0
_DEFAULT_BROAD_ANCHOR_PCT = 0.0
_DEFAULT_DEFENSIVE_FLOOR_PCT = 0.0

# Hard cap defaults — match the existing user_profile defaults in target_weights.py
_DEFAULT_MAX_SINGLE_PCT = 25.0
_DEFAULT_MAX_SECTOR_PCT = 40.0


# ---------------------------------------------------------------------------
# Public types — unchanged from v1 so downstream code (slotting, diff, actions,
# API serializer) keeps working without modification.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Slot:
    """One band of the model portfolio."""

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
        return round(sum(s.target_weight_pct for s in self.slots), 2)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def blank_profile_default() -> dict[str, Any]:
    """Sensible defaults when no profile or partial profile is provided.

    Defaults to RT=5 (moderate), no IPS floors set, no themes, no excluded
    sectors. With all floors at 0, the user gets a pure RT-driven mix.
    """
    return {
        "risk_tolerance": 5,
        "time_horizon": "medium",
        "themes": {},
        "constraints": [],
        "cash_floor_pct": _DEFAULT_CASH_FLOOR_PCT,
        "broad_anchor_pct": _DEFAULT_BROAD_ANCHOR_PCT,
        "defensive_floor_pct": _DEFAULT_DEFENSIVE_FLOOR_PCT,
        "max_single_position_pct": _DEFAULT_MAX_SINGLE_PCT,
        "max_sector_pct": _DEFAULT_MAX_SECTOR_PCT,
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


def _f(v: Any, default: float = 0.0) -> float:
    try:
        return float(v) if v is not None else default
    except (TypeError, ValueError):
        return default


def _residual_split(rt: int) -> tuple[float, float, float]:
    """Return (core, upside, sector) shares of the residual based on RT.

    Linear in RT, then clamped. Always sums to 1.0.
    """
    core = max(0.30, 0.70 - 0.05 * rt)
    upside = min(0.55, 0.05 + 0.05 * rt)
    sector = max(0.0, 1.0 - core - upside)
    return core, upside, sector


def _sector_picks_count(num_themes: int, num_top_sectors: int) -> int:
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
    """Choose up to ``n`` sector hints for sector_growth slots.

    Order: user-themed top-momentum first, then top-momentum, then mid. Excluded
    sectors filtered out. None placeholders pad to ``n`` if data is thin.
    """
    user_theme_set = {str(k).lower() for k in (user_themes or {}).keys()}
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

    top_in_regime = [s.sector for s in regime.sectors if s.bucket == "top" and s.sector not in excluded_sectors]
    mid_in_regime = [s.sector for s in regime.sectors if s.bucket == "mid" and s.sector not in excluded_sectors]

    picked: list[str | None] = []
    for s in user_sector_hints:
        if s in top_in_regime and s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    for s in top_in_regime:
        if s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    for s in mid_in_regime:
        if s not in picked:
            picked.append(s)
            if len(picked) == n:
                return picked
    while len(picked) < n:
        picked.append(None)
    return picked


def _clamp_per_pick(category_weight: float, n_picks: int, max_single: float) -> tuple[float, float]:
    """Per-pick weight is capped at ``max_single``. Returns (per_pick, total_used).

    Excess (category_weight - total_used) spills to the caller — they're
    responsible for routing it back to broad_anchor or cash.
    """
    if n_picks <= 0:
        return 0.0, 0.0
    raw = category_weight / n_picks
    if raw <= max_single:
        return raw, category_weight
    return max_single, max_single * n_picks


# ---------------------------------------------------------------------------
# Composer
# ---------------------------------------------------------------------------


def compose(
    *,
    profile: dict[str, Any] | None = None,
    regime: RegimeSnapshot | None = None,
) -> CompositionSpec:
    """Build a CompositionSpec from an IPS profile + regime snapshot."""
    profile = {**blank_profile_default(), **(profile or {})}
    regime = regime or default_regime_snapshot()

    rt = _clamp_rt(profile.get("risk_tolerance"))
    horizon = _normalize_horizon(profile.get("time_horizon"))
    user_themes = profile.get("themes") or {}
    constraints = profile.get("constraints") or []
    excluded_sectors = {str(s) for s in constraints if isinstance(s, str)}

    cash_floor = max(0.0, _f(profile.get("cash_floor_pct")))
    broad_floor = max(0.0, _f(profile.get("broad_anchor_pct")))
    defensive_floor = max(0.0, _f(profile.get("defensive_floor_pct")))
    max_single = max(1.0, _f(profile.get("max_single_position_pct"), _DEFAULT_MAX_SINGLE_PCT))

    # Floors: if combined > 100, scale them down proportionally.
    floor_total = cash_floor + broad_floor + defensive_floor
    if floor_total > 100.0 and floor_total > 0:
        scale = 100.0 / floor_total
        cash_floor *= scale
        broad_floor *= scale
        defensive_floor *= scale
        floor_total = 100.0

    residual = max(0.0, 100.0 - floor_total)
    core_share, upside_share, sector_share = _residual_split(rt)
    core_weight = residual * core_share
    upside_weight = residual * upside_share
    sector_weight = residual * sector_share

    # Slot counts — sector count scales with theme + regime breadth.
    num_themes = len(user_themes)
    num_top = sum(1 for s in regime.sectors if s.bucket == "top")
    sector_n = _sector_picks_count(num_themes, num_top)
    core_n = DEFAULT_SLOT_PICKS["individual_core"]
    upside_n = DEFAULT_SLOT_PICKS["individual_upside"]
    defensive_n = DEFAULT_SLOT_PICKS["defensive"]

    # Per-pick clamps — overflow spills to broad_anchor (or cash if no anchor).
    spill = 0.0

    core_per, core_used = _clamp_per_pick(core_weight, core_n, max_single)
    spill += core_weight - core_used
    upside_per, upside_used = _clamp_per_pick(upside_weight, upside_n, max_single)
    spill += upside_weight - upside_used
    # Sector slots split across multiple sectors; per-pick = sector_weight / sector_n
    sector_per, sector_used = _clamp_per_pick(sector_weight, sector_n, max_single)
    spill += sector_weight - sector_used

    if broad_floor > 0:
        broad_floor += spill
        spill = 0.0
    else:
        # No anchor: spill goes to cash so the model still sums to 100.
        cash_floor += spill
        spill = 0.0

    sector_hints = _select_sector_hints(regime, user_themes, excluded_sectors, sector_n)
    regime_rationale = (
        f"{regime.regime.replace('_', '-')} regime (broad {regime.broad_trend}, vol {regime.vol_regime})"
    )

    slots: list[Slot] = []

    if broad_floor > 0:
        slots.append(Slot(
            kind="broad_core",
            target_weight_pct=round(broad_floor, 2),
            picks_wanted=1,
            sector_hint=None,
            label="Core broad-market ETF (IPS anchor)",
            rationale="IPS broad-anchor floor + overflow from capped slots",
        ))

    # Sector slots — each at sector_per weight, one slot per hint.
    if sector_n > 0 and sector_per > 0:
        for hint in sector_hints:
            slots.append(Slot(
                kind="sector_growth",
                target_weight_pct=round(sector_per, 2),
                picks_wanted=1,
                sector_hint=hint,
                label=f"Sector ETF — {hint}" if hint else "Sector ETF",
                rationale=f"sector tilt via {regime_rationale}",
            ))

    if core_per > 0:
        slots.append(Slot(
            kind="individual_core",
            target_weight_pct=round(core_per * core_n, 2),
            picks_wanted=core_n,
            sector_hint=None,
            label="Individual large/mega-cap stocks",
            rationale=f"residual core share at RT {rt}",
        ))

    if upside_per > 0:
        slots.append(Slot(
            kind="individual_upside",
            target_weight_pct=round(upside_per * upside_n, 2),
            picks_wanted=upside_n,
            sector_hint=None,
            label="High-conviction speculative",
            rationale=f"residual upside share at RT {rt} (aggressive allocation)",
        ))

    if defensive_floor > 0:
        slots.append(Slot(
            kind="defensive",
            target_weight_pct=round(defensive_floor, 2),
            picks_wanted=defensive_n,
            sector_hint=None,
            label="Defensive sleeve (IPS floor)",
            rationale="IPS defensive floor — low-vol / dividend ETFs",
        ))

    cash_pct = round(cash_floor, 2)
    slots.append(Slot(
        kind="cash",
        target_weight_pct=cash_pct,
        picks_wanted=0,
        sector_hint=None,
        label="Cash",
        rationale="IPS cash floor" if cash_pct > 0 else "no cash floor set",
    ))

    # Final defensive rebalance for rounding drift.
    total = sum(s.target_weight_pct for s in slots)
    if abs(total - 100.0) > 0.05 and total > 0:
        scale = 100.0 / total
        slots = [
            Slot(
                kind=s.kind,
                target_weight_pct=round(s.target_weight_pct * scale, 2),
                picks_wanted=s.picks_wanted,
                sector_hint=s.sector_hint,
                label=s.label,
                rationale=s.rationale,
            )
            for s in slots
        ]

    notes: list[str] = [
        f"RT {rt} → residual split core/upside/sector = "
        f"{core_share*100:.0f}/{upside_share*100:.0f}/{sector_share*100:.0f}",
        f"IPS floors: cash={cash_floor:.1f}%, broad_anchor={broad_floor:.1f}%, "
        f"defensive={defensive_floor:.1f}%",
        regime_rationale,
    ]
    if excluded_sectors:
        notes.append(f"excluded sectors: {sorted(excluded_sectors)}")

    return CompositionSpec(
        slots=tuple(slots),
        cash_pct=cash_pct,
        regime_label=regime.regime,
        risk_tolerance=rt,
        horizon=horizon,
        notes=tuple(notes),
    )
