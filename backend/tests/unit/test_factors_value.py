"""Unit tests for value factor computation."""

from __future__ import annotations

from portfolio_intel.factors.value import compute


def test_value_handles_full_input():
    out = compute({
        "pe_ttm": 20, "ps_ttm": 5, "pb": 3, "ev_ebitda": 15,
        "fcf": 10_000_000_000, "market_cap": 100_000_000_000,
    })
    assert out["pe_ttm"] == 20
    assert out["fcf_yield"] == 0.1


def test_value_negative_pe_drops_to_none():
    out = compute({"pe_ttm": -5, "ps_ttm": 4, "pb": 2, "ev_ebitda": 10, "fcf": None, "market_cap": None})
    assert out["pe_ttm"] is None
    assert out["fcf_yield"] is None


def test_value_zero_pe_drops_to_none():
    out = compute({"pe_ttm": 0, "ps_ttm": 4, "pb": 2, "ev_ebitda": 10, "fcf": 1, "market_cap": 100})
    assert out["pe_ttm"] is None


def test_value_missing_inputs_return_none():
    out = compute({})
    assert all(v is None for v in out.values())
