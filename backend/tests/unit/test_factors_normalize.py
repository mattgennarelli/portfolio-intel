"""Unit tests for normalization pipeline."""

from __future__ import annotations

import math

from portfolio_intel.factors.normalize import LOWER_IS_BETTER, normalize_subfactors


def test_normalize_basic_zscore():
    features = {
        "AAA": {"pe_ttm": 10, "roe": 0.20},
        "BBB": {"pe_ttm": 20, "roe": 0.10},
        "CCC": {"pe_ttm": 30, "roe": 0.05},
    }
    sectors = {"AAA": "Information Technology", "BBB": "Information Technology", "CCC": "Information Technology"}
    out = normalize_subfactors(features, sectors)
    aaa_pe = out["AAA"]["pe_ttm"]
    ccc_pe = out["CCC"]["pe_ttm"]
    assert aaa_pe > ccc_pe
    aaa_roe = out["AAA"]["roe"]
    ccc_roe = out["CCC"]["roe"]
    assert aaa_roe > ccc_roe


def test_lower_is_better_set_complete():
    assert "pe_ttm" in LOWER_IS_BETTER
    assert "ps_ttm" in LOWER_IS_BETTER
    assert "debt_to_equity" in LOWER_IS_BETTER
    assert "roe" not in LOWER_IS_BETTER


def test_normalize_handles_missing_values():
    features = {
        "AAA": {"pe_ttm": 10},
        "BBB": {"pe_ttm": None},
    }
    sectors = {"AAA": "Tech", "BBB": "Tech"}
    out = normalize_subfactors(features, sectors)
    assert "pe_ttm" in out["AAA"]
    assert "pe_ttm" not in out["BBB"]
