"""Unit tests for the composition diff engine."""

from __future__ import annotations

import pytest

from portfolio_intel.composition.framework import CompositionSpec, Slot
from portfolio_intel.diff.engine import classify_holding, diff_portfolio
from portfolio_intel.slotting.rank import SlotPick
from portfolio_intel.slotting.service import FilledSlot, ModelPortfolio


def _slot(kind, weight, hint=None, picks_wanted=1):
    return Slot(kind=kind, target_weight_pct=weight, picks_wanted=picks_wanted, sector_hint=hint, label=kind)


def _filled(slot, picks: list[str]):
    pp = tuple(
        SlotPick(ticker=tk, score_rank=i + 1, composite_zscore=1.0, reasoning="", raw={"ticker": tk})
        for i, tk in enumerate(picks)
    )
    return FilledSlot(slot=slot, picks=pp)


def _spec_full():
    """Stable test composition with all five slot kinds + cash."""
    return CompositionSpec(
        slots=(
            _slot("broad_core", 60.0),
            _slot("sector_growth", 10.0, hint="Information Technology"),
            _slot("sector_growth", 10.0, hint="Energy"),
            _slot("individual_core", 10.0, picks_wanted=2),
            _slot("defensive", 5.0),
            _slot("cash", 5.0, picks_wanted=0),
        ),
        cash_pct=5.0,
        regime_label="neutral",
        risk_tolerance=5,
        horizon="medium",
    )


def _model(spec):
    return ModelPortfolio(
        spec=spec,
        filled_slots=(
            _filled(spec.slots[0], ["VTI"]),
            _filled(spec.slots[1], ["XLK"]),
            _filled(spec.slots[2], ["XLE"]),
            _filled(spec.slots[3], ["NVDA", "MSFT"]),
            _filled(spec.slots[4], ["XLU"]),
            FilledSlot(slot=spec.slots[5], picks=()),
        ),
        held_tickers=frozenset(),
    )


def _holding(ticker, w, *, is_etf=False, sector=None, bucket="large", z=0.5):
    return {
        "ticker": ticker,
        "current_weight_pct": w,
        "is_etf": is_etf,
        "sector": sector,
        "market_cap_bucket": bucket,
        "composite_zscore": z,
    }


def test_classify_canonical_broad_etf_to_broad_core():
    spec = _spec_full()
    kind, _ = classify_holding(_holding("VTI", 60, is_etf=True), slots=spec.slots)
    assert kind == "broad_core"


def test_classify_sector_etf_matched_to_hint():
    spec = _spec_full()
    kind, _ = classify_holding(
        _holding("XLK", 10, is_etf=True, sector="Information Technology"),
        slots=spec.slots,
    )
    assert kind == "sector_growth"


def test_classify_defensive_etf_to_defensive_slot():
    spec = _spec_full()
    kind, _ = classify_holding(_holding("XLU", 5, is_etf=True, sector="Utilities"), slots=spec.slots)
    assert kind == "defensive"


def test_classify_large_cap_stock_to_individual_core():
    spec = _spec_full()
    kind, _ = classify_holding(_holding("MSFT", 5, bucket="mega"), slots=spec.slots)
    assert kind == "individual_core"


def test_classify_stock_in_defensive_sector_does_not_land_in_defensive_slot():
    """Regression: OKLO (Utilities stock) was being classified as 'defensive'.
    Stocks must never qualify for the defensive slot — only ETFs do."""
    spec = _spec_full()
    # OKLO-style: large-cap stock, Utilities sector
    kind, reason = classify_holding(
        _holding("OKLO", 8, is_etf=False, sector="Utilities", bucket="large"),
        slots=spec.slots,
    )
    assert kind == "individual_core"
    assert "Utilities" not in reason


def test_classify_canonical_spdr_etf_matches_hint_even_with_null_sector():
    """Regression: XLK should map to the Info Tech sector_growth slot even when
    its `sector` column is null in the tickers table."""
    spec = _spec_full()
    kind, reason = classify_holding(
        _holding("XLK", 10, is_etf=True, sector=None),
        slots=spec.slots,
    )
    assert kind == "sector_growth"


def test_classify_defensive_etf_in_defensive_sector_still_lands_defensive():
    """An actual defensive ETF (e.g. holding sector=Utilities, is_etf=True, not in
    DEFENSIVE_ETFS canonical list) should still land defensively via rule 4."""
    spec = _spec_full()
    kind, reason = classify_holding(
        _holding("CUSTOM_UTIL_ETF", 5, is_etf=True, sector="Utilities"),
        slots=spec.slots,
    )
    assert kind == "defensive"


def test_classify_unknown_etf_falls_back_to_sector_growth():
    """An ETF that doesn't match a hint still lands in sector_growth (the catch-all ETF slot)."""
    spec = _spec_full()
    kind, _ = classify_holding(_holding("SMH", 5, is_etf=True, sector="Information Technology"), slots=spec.slots)
    assert kind == "sector_growth"
    # No hint match still puts the ETF in sector_growth as a last resort:
    kind2, _ = classify_holding(_holding("ARKK", 2, is_etf=True, sector=None), slots=spec.slots)
    assert kind2 == "sector_growth"


def test_classify_misfit_when_excluded_sector():
    spec = _spec_full()
    kind, reason = classify_holding(
        _holding("XOM", 5, sector="Energy", bucket="mega"),
        slots=spec.slots,
        excluded_sectors={"Energy"},
    )
    assert kind is None
    assert "Energy" in reason


def test_diff_empty_portfolio_all_slots_are_gaps():
    spec = _spec_full()
    report = diff_portfolio(_model(spec), holdings=[])
    gap_kinds = {g.slot.kind for g in report.gaps}
    assert "broad_core" in gap_kinds
    assert "sector_growth" in gap_kinds
    assert "individual_core" in gap_kinds
    assert "defensive" in gap_kinds
    # Cash is never a gap
    assert "cash" not in gap_kinds


def test_diff_overlap_when_held_matches_slot():
    spec = _spec_full()
    holdings = [
        _holding("VTI", 60, is_etf=True),
        _holding("MSFT", 8, bucket="mega"),
        _holding("XLK", 9, is_etf=True, sector="Information Technology"),
    ]
    report = diff_portfolio(_model(spec), holdings=holdings)
    overlap_tickers = {o.ticker for o in report.overlaps}
    assert overlap_tickers == {"VTI", "MSFT", "XLK"}


def test_diff_misfit_when_holding_does_not_fit():
    spec = _spec_full()
    holdings = [_holding("BTC", 5, is_etf=False, sector="Cryptocurrency", bucket=None)]
    report = diff_portfolio(_model(spec), holdings=holdings)
    misfit_tickers = {m.ticker for m in report.misfits}
    assert "BTC" in misfit_tickers


def test_diff_underfill_triggers_gap_with_held_in_slot():
    """If a slot is partially filled (e.g. broad_core at 20% of 60% target → underfill)."""
    spec = _spec_full()
    holdings = [_holding("VTI", 20, is_etf=True)]
    report = diff_portfolio(_model(spec), holdings=holdings)
    bc_gap = next((g for g in report.gaps if g.slot.kind == "broad_core"), None)
    assert bc_gap is not None
    assert "VTI" in bc_gap.held_in_slot
    assert bc_gap.shortfall_pct > 0


def test_diff_no_gap_when_well_filled():
    """If current weight >= 50% of target, no gap surfaces (UNDERFILL_RATIO threshold)."""
    spec = _spec_full()
    holdings = [_holding("VTI", 40, is_etf=True)]  # 40 / 60 = 0.67 > 0.50
    report = diff_portfolio(_model(spec), holdings=holdings)
    assert all(g.slot.kind != "broad_core" for g in report.gaps)


def test_diff_excluded_sector_appears_as_misfit():
    spec = _spec_full()
    holdings = [_holding("XOM", 5, sector="Energy", bucket="mega")]
    report = diff_portfolio(_model(spec), holdings=holdings, excluded_sectors={"Energy"})
    assert any(m.ticker == "XOM" for m in report.misfits)


def test_diff_to_dict_jsonable():
    spec = _spec_full()
    report = diff_portfolio(_model(spec), holdings=[_holding("VTI", 60, is_etf=True)])
    d = report.to_dict()
    assert {"gaps", "misfits", "overlaps", "holding_fits"} <= d.keys()
