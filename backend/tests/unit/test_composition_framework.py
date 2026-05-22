"""Unit tests for the IPS-driven composition framework (v2).

Key differences from v1:
  - No hard-coded RT lookup table → tests assert behavior, not specific numbers.
  - Broad-core slot only appears when broad_anchor_pct > 0 (IPS floor).
  - Regime + horizon do NOT shift weights (only sector hints).
  - RT drives the residual split (core / upside / sector shares).
"""

from __future__ import annotations

from datetime import date

import pytest

from portfolio_intel.composition import CompositionSpec, compose
from portfolio_intel.composition.framework import _residual_split
from portfolio_intel.regime.signals import RegimeSnapshot, SectorMomentum, default_regime_snapshot


def _regime(label: str = "neutral", sectors: list[SectorMomentum] | None = None) -> RegimeSnapshot:
    return RegimeSnapshot(
        as_of=date.today(),
        regime=label,
        broad_trend="neutral" if label != "defensive" else "down",
        broad_50d_return_pct=None,
        broad_200d_return_pct=None,
        vol_regime="normal" if label != "defensive" else "high",
        vol_ratio=None,
        sectors=tuple(sectors or []),
    )


def _top_sector(ticker: str, sector: str, rank: int = 1) -> SectorMomentum:
    return SectorMomentum(ticker=ticker, sector=sector, return_pct=10.0, rank=rank, bucket="top")


def _w(spec: CompositionSpec, kind: str) -> float:
    return sum(s.target_weight_pct for s in spec.slots if s.kind == kind)


# ---------------------------------------------------------------------------
# Residual split (pure RT function)
# ---------------------------------------------------------------------------


def test_residual_split_sums_to_one_for_all_rt():
    for rt in range(1, 11):
        c, u, s = _residual_split(rt)
        assert abs(c + u + s - 1.0) < 1e-9, f"rt={rt} sum={c+u+s}"


def test_residual_split_rt1_core_heavy():
    c, u, s = _residual_split(1)
    assert c > u  # RT=1 should have more core than upside
    assert c >= 0.65 - 1e-6


def test_residual_split_rt10_upside_heavy():
    c, u, s = _residual_split(10)
    assert u > c  # RT=10 inverts
    assert u >= 0.50


def test_residual_split_monotonic_in_rt():
    # core_share decreases (non-strictly) and upside_share increases as RT rises
    cores = [_residual_split(rt)[0] for rt in range(1, 11)]
    upsides = [_residual_split(rt)[1] for rt in range(1, 11)]
    for a, b in zip(cores, cores[1:]):
        assert b <= a + 1e-9
    for a, b in zip(upsides, upsides[1:]):
        assert b >= a - 1e-9


# ---------------------------------------------------------------------------
# IPS floors are honored
# ---------------------------------------------------------------------------


def test_no_floors_means_no_cash_no_broad_anchor_no_defensive_slot():
    """Default profile has all floors at 0 → no broad_core, no defensive, no cash slot weight."""
    spec = compose(profile={"risk_tolerance": 5}, regime=default_regime_snapshot())
    assert _w(spec, "broad_core") == 0
    assert _w(spec, "defensive") == 0
    assert _w(spec, "cash") == 0


def test_cash_floor_is_honored():
    spec = compose(profile={"risk_tolerance": 5, "cash_floor_pct": 10}, regime=default_regime_snapshot())
    assert _w(spec, "cash") >= 10.0


def test_broad_anchor_floor_creates_broad_core_slot():
    spec = compose(profile={"risk_tolerance": 5, "broad_anchor_pct": 25}, regime=default_regime_snapshot())
    assert _w(spec, "broad_core") >= 25.0


def test_defensive_floor_creates_defensive_slot():
    spec = compose(profile={"risk_tolerance": 5, "defensive_floor_pct": 10}, regime=default_regime_snapshot())
    assert _w(spec, "defensive") >= 10.0


def test_oversize_floors_scale_down_to_100():
    """If floors sum > 100, they scale proportionally (they're floors, not voluntary)."""
    spec = compose(profile={
        "risk_tolerance": 5,
        "cash_floor_pct": 60,
        "broad_anchor_pct": 60,
    }, regime=default_regime_snapshot())
    total_floor = _w(spec, "cash") + _w(spec, "broad_core")
    assert abs(total_floor - 100.0) < 1.0


# ---------------------------------------------------------------------------
# RT drives residual split
# ---------------------------------------------------------------------------


def test_rt10_has_more_upside_than_rt1():
    low = compose(profile={"risk_tolerance": 1}, regime=default_regime_snapshot())
    high = compose(profile={"risk_tolerance": 10}, regime=default_regime_snapshot())
    assert _w(high, "individual_upside") > _w(low, "individual_upside")
    assert _w(high, "individual_core") < _w(low, "individual_core")


def test_floors_reduce_residual_proportionally():
    """Adding a 25% broad_anchor floor shrinks individual_core + individual_upside + sector_growth."""
    no_floor = compose(profile={"risk_tolerance": 5}, regime=default_regime_snapshot())
    with_floor = compose(profile={"risk_tolerance": 5, "broad_anchor_pct": 25}, regime=default_regime_snapshot())
    residual_no = _w(no_floor, "individual_core") + _w(no_floor, "individual_upside") + _w(no_floor, "sector_growth")
    residual_with = _w(with_floor, "individual_core") + _w(with_floor, "individual_upside") + _w(with_floor, "sector_growth")
    assert residual_with < residual_no
    assert abs(residual_no - residual_with - 25.0) < 1.0  # the missing 25% became broad anchor


# ---------------------------------------------------------------------------
# Regime and horizon do NOT change weights (only sector hints)
# ---------------------------------------------------------------------------


def test_defensive_regime_does_not_shift_weights():
    """IPS is a stated policy — it doesn't drift with the wind."""
    base = compose(profile={"risk_tolerance": 5}, regime=_regime("neutral"))
    defn = compose(profile={"risk_tolerance": 5}, regime=_regime("defensive"))
    for kind in ("individual_core", "individual_upside", "sector_growth", "broad_core", "cash", "defensive"):
        assert _w(base, kind) == pytest.approx(_w(defn, kind), abs=0.5), f"{kind} weight shifted by regime"


def test_horizon_does_not_shift_weights():
    short = compose(profile={"risk_tolerance": 5, "time_horizon": "short"}, regime=_regime("neutral"))
    long = compose(profile={"risk_tolerance": 5, "time_horizon": "long"}, regime=_regime("neutral"))
    for kind in ("individual_core", "individual_upside", "sector_growth", "broad_core", "cash", "defensive"):
        assert _w(short, kind) == pytest.approx(_w(long, kind), abs=0.5)


# ---------------------------------------------------------------------------
# Sector hints still respond to regime + themes (this part is OK to be data-driven)
# ---------------------------------------------------------------------------


def test_sector_hints_prefer_top_momentum_sectors():
    sectors = [
        _top_sector("XLK", "Information Technology", 1),
        _top_sector("XLE", "Energy", 2),
        SectorMomentum(ticker="XLU", sector="Utilities", return_pct=-1.0, rank=4, bucket="bottom"),
    ]
    spec = compose(profile={"risk_tolerance": 5}, regime=_regime("neutral", sectors))
    hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    assert "Information Technology" in hints
    assert "Utilities" not in hints


def test_user_themes_prioritized_among_top_momentum_sectors():
    sectors = [
        _top_sector("XLK", "Information Technology", 1),
        _top_sector("XLE", "Energy", 2),
        _top_sector("XLF", "Financials", 3),
    ]
    spec = compose(
        profile={"risk_tolerance": 5, "themes": {"ai/tech": 2.0, "energy": 1.5}},
        regime=_regime("neutral", sectors),
    )
    hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    assert "Information Technology" in hints
    assert "Energy" in hints


def test_excluded_sectors_not_picked():
    sectors = [
        _top_sector("XLE", "Energy", 1),
        _top_sector("XLF", "Financials", 2),
        _top_sector("XLK", "Information Technology", 3),
    ]
    spec = compose(
        profile={"risk_tolerance": 5, "constraints": ["Energy"]},
        regime=_regime("neutral", sectors),
    )
    hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    assert "Energy" not in hints


# ---------------------------------------------------------------------------
# Caps + invariants
# ---------------------------------------------------------------------------


def test_max_single_position_pct_clamps_per_pick_weight():
    """At RT=10 with no floors, upside_share is 55% across 3 picks = ~18.3% each.
    Setting max_single=10 should clip and spill excess to cash (no broad anchor here)."""
    no_cap = compose(profile={"risk_tolerance": 10}, regime=default_regime_snapshot())
    capped = compose(profile={"risk_tolerance": 10, "max_single_position_pct": 10}, regime=default_regime_snapshot())
    # No-cap: upside per-pick around 18%. Capped: should be 10%.
    upside_slots_capped = [s for s in capped.slots if s.kind == "individual_upside"]
    assert all(s.target_weight_pct / max(1, s.picks_wanted) <= 10.0 + 0.5 for s in upside_slots_capped)


def test_slots_sum_to_100_across_rt_range():
    """Invariant: total slot weight always equals 100 ± 0.5 regardless of inputs."""
    for rt in range(1, 11):
        for cash_floor, broad_anchor, defensive in [(0, 0, 0), (5, 25, 0), (10, 30, 5), (50, 0, 0)]:
            spec = compose(profile={
                "risk_tolerance": rt,
                "cash_floor_pct": cash_floor,
                "broad_anchor_pct": broad_anchor,
                "defensive_floor_pct": defensive,
            }, regime=default_regime_snapshot())
            total = sum(s.target_weight_pct for s in spec.slots)
            assert abs(total - 100.0) < 0.5, (
                f"rt={rt} floors=({cash_floor},{broad_anchor},{defensive}) total={total}"
            )


def test_cash_slot_always_present_even_when_zero():
    """Cash slot is always in the spec so the diff engine can reason about it."""
    spec = compose(profile={"risk_tolerance": 10}, regime=default_regime_snapshot())
    cash_slots = [s for s in spec.slots if s.kind == "cash"]
    assert len(cash_slots) == 1


def test_to_dict_serialization_is_jsonable():
    spec = compose(profile={"risk_tolerance": 5, "broad_anchor_pct": 20}, regime=_regime("neutral"))
    d = spec.to_dict()
    assert "slots" in d and isinstance(d["slots"], list)
    assert "regime_label" in d
    assert all("kind" in s and "target_weight_pct" in s for s in d["slots"])
