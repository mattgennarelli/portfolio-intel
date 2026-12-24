"""Unit tests for the slotting categorizer ranking functions."""

from __future__ import annotations

from portfolio_intel.composition.framework import CompositionSpec, Slot
from portfolio_intel.slotting.rank import (
    DEFENSIVE_ETFS,
    rank_for_broad_core,
    rank_for_defensive,
    rank_for_individual_core,
    rank_for_individual_upside,
    rank_for_sector_growth,
)
from portfolio_intel.slotting.service import fill_composition


def _row(
    ticker: str,
    *,
    is_etf: bool = False,
    sector: str | None = None,
    bucket: str | None = "large",
    z: float = 0.0,
    growth: float = 0.0,
    momentum: float = 0.0,
) -> dict:
    return {
        "ticker": ticker,
        "is_etf": is_etf,
        "sector": sector,
        "market_cap_bucket": bucket,
        "composite_zscore": z,
        "growth_score": growth,
        "momentum_score": momentum,
    }


def test_broad_core_prefers_canonical_allowlist_order():
    pool = [
        _row("VOO", is_etf=True, z=0.1),
        _row("VTI", is_etf=True, z=-0.1),
        _row("SPY", is_etf=True, z=2.0),
    ]
    picks = rank_for_broad_core(pool, picks_wanted=1)
    # VTI is first in BROAD_CORE_TICKERS allow list — should win even with a lower z than SPY.
    assert picks[0].ticker == "VTI"


def test_broad_core_falls_back_to_other_etfs():
    pool = [_row("SPYG", is_etf=True, z=1.0)]
    picks = rank_for_broad_core(pool, picks_wanted=1)
    assert picks and picks[0].ticker == "SPYG"
    assert "fallback" in picks[0].reasoning


def test_broad_core_empty_pool_yields_empty():
    assert rank_for_broad_core([]) == []


def test_sector_growth_matches_hint_case_insensitive():
    pool = [
        _row("XLK", is_etf=True, sector="Information Technology", z=1.0),
        _row("XLE", is_etf=True, sector="Energy", z=2.0),
        _row("XLF", is_etf=True, sector="Financials", z=0.5),
    ]
    picks = rank_for_sector_growth(pool, sector_hint="information technology", picks_wanted=1)
    assert picks and picks[0].ticker == "XLK"


def test_sector_growth_matches_canonical_spdr_when_sector_column_is_null():
    """Regression: SPDR sector ETFs in our DB often have sector=NULL.
    The slotter must still recognize them by canonical SECTOR_ETF_MAP."""
    pool = [
        _row("XLK", is_etf=True, sector=None, z=1.5),  # sector NULL but XLK is the canonical IT ETF
        _row("VOO", is_etf=True, sector=None, z=2.0),  # broad ETF, should NOT match IT hint
    ]
    picks = rank_for_sector_growth(pool, sector_hint="Information Technology", picks_wanted=1)
    assert picks and picks[0].ticker == "XLK"


def test_sector_growth_no_hint_uses_highest_z():
    pool = [
        _row("XLK", is_etf=True, sector="Information Technology", z=1.0),
        _row("XLE", is_etf=True, sector="Energy", z=2.0),
    ]
    picks = rank_for_sector_growth(pool, sector_hint=None, picks_wanted=1)
    assert picks[0].ticker == "XLE"


def test_individual_core_filters_to_large_mega():
    pool = [
        _row("NVDA", bucket="mega", z=3.0),
        _row("CRWD", bucket="large", z=1.5),
        _row("DEMC", bucket="small", z=2.5),  # excluded
        _row("VTI", is_etf=True, bucket=None, z=2.0),  # excluded — ETF
    ]
    picks = rank_for_individual_core(pool, picks_wanted=3)
    tickers = [p.ticker for p in picks]
    assert "NVDA" in tickers
    assert "CRWD" in tickers
    assert "DEMC" not in tickers
    assert "VTI" not in tickers
    # Ordering by z desc
    assert tickers[0] == "NVDA"


def test_individual_upside_weights_growth_momentum_over_z():
    pool = [
        _row("CRWD", bucket="mid", z=0.5, growth=2.0, momentum=2.0),
        _row("AXON", bucket="mid", z=2.0, growth=0.3, momentum=0.3),
    ]
    picks = rank_for_individual_upside(pool, picks_wanted=2)
    # CRWD scores 2.0 + 2.0 + 0.25 = 4.25; AXON scores 0.3 + 0.3 + 1.0 = 1.6
    assert picks[0].ticker == "CRWD"


def test_individual_upside_excludes_large_and_mega_caps():
    """A pick the diff engine would file under another slot can never fill this one."""
    pool = [
        _row("XOM", bucket="mega", z=3.0, growth=3.0, momentum=3.0),
        _row("CRWD", bucket="large", z=3.0, growth=3.0, momentum=3.0),
        _row("CROX", bucket="mid", z=0.1),
        _row("TINY", bucket="small", z=0.0),
    ]
    assert [p.ticker for p in rank_for_individual_upside(pool)] == ["CROX", "TINY"]


def test_defensive_prefers_canonical_etfs_first():
    pool = [
        _row("XLU", is_etf=True, sector="Utilities", z=0.5),
        _row("XLP", is_etf=True, sector="Consumer Staples", z=1.0),
        _row("KO", bucket="mega", sector="Consumer Staples", z=2.0),
    ]
    picks = rank_for_defensive(pool, picks_wanted=2)
    tickers = [p.ticker for p in picks]
    # canonical first; XLU/XLP both qualify; KO would only come after
    assert tickers[0] in DEFENSIVE_ETFS
    assert tickers[1] in DEFENSIVE_ETFS


def test_defensive_fallback_to_sector_when_no_canonical_etf():
    pool = [
        _row("KO", bucket="mega", sector="Consumer Staples", z=2.0),
        _row("PG", bucket="mega", sector="Consumer Staples", z=1.5),
        _row("NVDA", bucket="mega", sector="Information Technology", z=3.0),
    ]
    picks = rank_for_defensive(pool, picks_wanted=2)
    tickers = [p.ticker for p in picks]
    assert "NVDA" not in tickers
    assert "KO" in tickers


def test_fill_composition_assembles_picks_from_pool():
    pool = [
        _row("VTI", is_etf=True, sector=None, bucket=None, z=1.0),
        _row("XLK", is_etf=True, sector="Information Technology", z=1.5),
        _row("NVDA", bucket="mega", sector="Information Technology", z=3.0),
        _row("CRWD", bucket="large", sector="Information Technology", z=1.5, growth=2.0, momentum=1.5),
        _row("CROX", bucket="mid", sector="Consumer Discretionary", z=0.2),
        _row("XLU", is_etf=True, sector="Utilities", z=0.3),
    ]
    spec = CompositionSpec(
        slots=(
            Slot(kind="broad_core", target_weight_pct=60.0, picks_wanted=1),
            Slot(kind="sector_growth", target_weight_pct=20.0, picks_wanted=1, sector_hint="Information Technology"),
            Slot(kind="individual_core", target_weight_pct=10.0, picks_wanted=2),
            Slot(kind="individual_upside", target_weight_pct=5.0, picks_wanted=1),
            Slot(kind="defensive", target_weight_pct=5.0, picks_wanted=1),
            Slot(kind="cash", target_weight_pct=5.0, picks_wanted=0),
        ),
        cash_pct=5.0,
        regime_label="neutral",
        risk_tolerance=5,
        horizon="medium",
    )
    model = fill_composition(spec, pool=pool)
    # Each non-cash slot has at least one pick
    for fs in model.filled_slots:
        if fs.slot.kind == "cash":
            continue
        assert fs.picks, f"empty picks for {fs.slot.kind}"
    # No duplicate tickers across slots
    tickers = [p.ticker for fs in model.filled_slots for p in fs.picks]
    assert len(tickers) == len(set(tickers))


def test_fill_composition_no_double_pick_when_pool_is_thin():
    """If the pool is small, used tickers should not be re-picked across slots."""
    pool = [
        _row("XLK", is_etf=True, sector="Information Technology", z=2.0),
        _row("VTI", is_etf=True, sector=None, bucket=None, z=1.0),
    ]
    spec = CompositionSpec(
        slots=(
            Slot(kind="broad_core", target_weight_pct=60.0, picks_wanted=1),
            Slot(kind="sector_growth", target_weight_pct=20.0, picks_wanted=1, sector_hint="Information Technology"),
            Slot(kind="sector_growth", target_weight_pct=10.0, picks_wanted=1, sector_hint=None),
            Slot(kind="cash", target_weight_pct=10.0, picks_wanted=0),
        ),
        cash_pct=10.0,
        regime_label="neutral",
        risk_tolerance=5,
        horizon="medium",
    )
    model = fill_composition(spec, pool=pool)
    tickers = [p.ticker for fs in model.filled_slots for p in fs.picks]
    assert len(tickers) == len(set(tickers))
