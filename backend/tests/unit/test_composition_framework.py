"""Unit tests for the composition framework."""

from __future__ import annotations

from datetime import date

import pytest

from portfolio_intel.composition import CompositionSpec, Slot, compose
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


def test_blank_profile_neutral_regime_matches_defaults():
    spec = compose(profile=None, regime=None)
    assert spec.regime_label == "neutral"
    assert spec.risk_tolerance == 5
    # Sum to ~100 within rounding
    assert abs(sum(s.target_weight_pct for s in spec.slots) - 100.0) < 0.5
    kinds = {s.kind for s in spec.slots}
    assert "broad_core" in kinds
    assert "sector_growth" in kinds
    assert "defensive" in kinds
    assert "cash" in kinds


def test_rt1_is_more_conservative_than_rt10():
    low = compose(profile={"risk_tolerance": 1}, regime=default_regime_snapshot())
    high = compose(profile={"risk_tolerance": 10}, regime=default_regime_snapshot())

    def w(spec, kind):
        return sum(s.target_weight_pct for s in spec.slots if s.kind == kind)

    # Low RT holds way more broad ETF + less individual stock
    assert w(low, "broad_core") > w(high, "broad_core")
    assert w(high, "individual_core") + w(high, "individual_upside") > w(low, "individual_core") + w(low, "individual_upside")
    # Low RT holds at least as much cash + defensive
    assert (w(low, "cash") + w(low, "defensive")) >= (w(high, "cash") + w(high, "defensive"))


def test_defensive_regime_increases_cash_and_defensive():
    base_regime = _regime("neutral")
    def_regime = _regime("defensive")
    base = compose(profile={"risk_tolerance": 5}, regime=base_regime)
    defn = compose(profile={"risk_tolerance": 5}, regime=def_regime)

    def w(spec, kind):
        return sum(s.target_weight_pct for s in spec.slots if s.kind == kind)

    assert w(defn, "cash") + w(defn, "defensive") > w(base, "cash") + w(base, "defensive")
    assert w(defn, "sector_growth") < w(base, "sector_growth")


def test_risk_on_regime_increases_sector_and_upside():
    base = compose(profile={"risk_tolerance": 8}, regime=_regime("neutral"))
    ro = compose(profile={"risk_tolerance": 8}, regime=_regime("risk_on"))

    def w(spec, kind):
        return sum(s.target_weight_pct for s in spec.slots if s.kind == kind)

    # In risk_on we shift broad → sector + upside; cash also goes down
    assert w(ro, "sector_growth") + w(ro, "individual_upside") > w(base, "sector_growth") + w(base, "individual_upside")
    assert w(ro, "cash") <= w(base, "cash")


def test_sector_hints_prefer_top_momentum_sectors():
    sectors = [
        _top_sector("XLK", "Information Technology", 1),
        _top_sector("XLE", "Energy", 2),
        _top_sector("XLF", "Financials", 3),
        # mid + bottom sectors to ensure they aren't preferred
        SectorMomentum(ticker="XLU", sector="Utilities", return_pct=-1.0, rank=4, bucket="bottom"),
    ]
    spec = compose(profile={"risk_tolerance": 5}, regime=_regime("neutral", sectors))
    sector_hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    # All hints should be top-bucket sectors, not bottom
    assert "Utilities" not in sector_hints
    assert "Information Technology" in sector_hints


def test_user_themes_prioritized_when_they_match_top_momentum():
    sectors = [
        _top_sector("XLK", "Information Technology", 1),
        _top_sector("XLE", "Energy", 2),
        _top_sector("XLF", "Financials", 3),
        SectorMomentum(ticker="XLV", sector="Health Care", return_pct=0.1, rank=4, bucket="mid"),
    ]
    profile = {"risk_tolerance": 5, "themes": {"ai/tech": 2.0, "energy": 1.5}}
    spec = compose(profile=profile, regime=_regime("neutral", sectors))
    hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    # Both themed top-momentum sectors should be first in the picks.
    assert "Information Technology" in hints
    assert "Energy" in hints


def test_excluded_sectors_not_picked():
    sectors = [
        _top_sector("XLE", "Energy", 1),
        _top_sector("XLF", "Financials", 2),
        _top_sector("XLK", "Information Technology", 3),
    ]
    profile = {"risk_tolerance": 5, "constraints": ["Energy"]}
    spec = compose(profile=profile, regime=_regime("neutral", sectors))
    hints = [s.sector_hint for s in spec.slots if s.kind == "sector_growth"]
    assert "Energy" not in hints


def test_cash_slot_always_present():
    spec = compose(profile={"risk_tolerance": 10}, regime=_regime("risk_on"))
    cash_slots = [s for s in spec.slots if s.kind == "cash"]
    assert len(cash_slots) == 1


def test_slots_sum_to_100_within_rounding_across_rt_range():
    """Invariant: total slot weight always equals 100 ± 0.5."""
    for rt in range(1, 11):
        for regime in ("risk_on", "neutral", "defensive"):
            for horizon in ("short", "medium", "long"):
                spec = compose(
                    profile={"risk_tolerance": rt, "time_horizon": horizon},
                    regime=_regime(regime),
                )
                total = sum(s.target_weight_pct for s in spec.slots)
                assert abs(total - 100.0) < 0.5, f"rt={rt} regime={regime} horizon={horizon} total={total}"


def test_long_horizon_more_equity_than_short():
    short = compose(profile={"risk_tolerance": 5, "time_horizon": "short"}, regime=_regime("neutral"))
    long = compose(profile={"risk_tolerance": 5, "time_horizon": "long"}, regime=_regime("neutral"))

    def w(spec, kind):
        return sum(s.target_weight_pct for s in spec.slots if s.kind == kind)

    assert w(short, "cash") > w(long, "cash")


def test_to_dict_serialization_is_jsonable():
    spec = compose(profile={"risk_tolerance": 5}, regime=_regime("neutral"))
    d = spec.to_dict()
    assert "slots" in d and isinstance(d["slots"], list)
    assert "regime_label" in d
    assert all("kind" in s and "target_weight_pct" in s for s in d["slots"])


def test_picks_count_grows_with_user_themes():
    sectors = [
        _top_sector(f"XL{i}", f"Sector{i}", i) for i in range(1, 6)
    ]
    few = compose(profile={"risk_tolerance": 5, "themes": {}}, regime=_regime("neutral", sectors))
    many = compose(profile={"risk_tolerance": 5, "themes": {"a": 1, "b": 1, "c": 1, "d": 1, "e": 1}},
                   regime=_regime("neutral", sectors))
    few_picks = sum(1 for s in few.slots if s.kind == "sector_growth")
    many_picks = sum(1 for s in many.slots if s.kind == "sector_growth")
    assert many_picks >= few_picks
