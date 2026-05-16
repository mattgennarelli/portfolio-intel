"""Unit tests for the deterministic side of the lazy thesis builder."""

from __future__ import annotations

import pytest

from portfolio_intel.theses.lazy import _stance_from_z, describe


def test_lead_for_etf_with_sector():
    view = describe(
        ticker="XLK",
        ticker_meta={"ticker": "XLK", "name": "Technology Select Sector SPDR Fund", "is_etf": True, "sector": "Information Technology"},
    )
    assert "exchange-traded fund" in view.lead.lower()
    assert "Information Technology" in view.lead


def test_lead_for_etf_without_sector_is_broad():
    view = describe(
        ticker="VTI",
        ticker_meta={"ticker": "VTI", "name": "Vanguard Total Stock Market ETF", "is_etf": True, "sector": None},
    )
    assert "diversified" in view.lead.lower()


def test_lead_for_large_cap_stock_includes_cap_phrase():
    view = describe(
        ticker="MSFT",
        ticker_meta={
            "ticker": "MSFT",
            "name": "Microsoft Corporation",
            "is_etf": False,
            "sector": "Information Technology",
            "industry": "Software—Infrastructure",
            "market_cap_bucket": "mega",
        },
    )
    assert "mega-cap" in view.lead
    assert "Microsoft" in view.lead


def test_lead_for_unknown_metadata_still_works():
    view = describe(ticker="XYZ", ticker_meta={})
    assert view.lead  # not empty
    assert "XYZ" in view.lead


def test_stance_from_z_table():
    assert _stance_from_z(2.0) == "STRONG_BUY"
    assert _stance_from_z(1.0) == "BUY"
    assert _stance_from_z(0.0) == "HOLD"
    assert _stance_from_z(-0.5) == "AVOID"
    assert _stance_from_z(-2.0) == "STRONG_AVOID"
    assert _stance_from_z(None) == "NO_DATA"


def test_factor_reasoning_picks_strongest_signals():
    view = describe(
        ticker="NVDA",
        ticker_meta={"ticker": "NVDA", "name": "NVIDIA", "is_etf": False, "sector": "Information Technology", "market_cap_bucket": "mega"},
        score={
            "composite_zscore": 2.0,
            "growth_score": 2.5,
            "momentum_score": 1.5,
            "value_score": -1.0,
            "quality_score": 0.1,
        },
    )
    # Top by |z|: growth (2.5) then momentum (1.5)
    assert "growth" in view.factor_reasoning
    assert "momentum" in view.factor_reasoning


def test_factor_reasoning_when_no_score():
    view = describe(ticker="XYZ", ticker_meta={"ticker": "XYZ"})
    assert "No factor score" in view.factor_reasoning


def test_describe_source_is_deterministic_only():
    view = describe(ticker="XYZ", ticker_meta={"ticker": "XYZ"})
    assert view.source == "deterministic_only"


def test_view_to_dict_jsonable():
    view = describe(
        ticker="MSFT",
        ticker_meta={"ticker": "MSFT", "name": "Microsoft", "is_etf": False, "sector": "Information Technology", "market_cap_bucket": "mega"},
        score={"composite_zscore": 1.5, "growth_score": 1.5, "confidence": 0.7},
    )
    d = view.to_dict()
    assert d["ticker"] == "MSFT"
    assert d["stance"] in {"BUY", "STRONG_BUY"}
    assert d["lead"]
    assert d["source"] == "deterministic_only"


def test_describe_does_not_call_llm_or_db():
    """Sanity: pure function — no exception when called repeatedly with no env."""
    for _ in range(5):
        view = describe(ticker="X", ticker_meta={"ticker": "X"})
        assert view is not None
