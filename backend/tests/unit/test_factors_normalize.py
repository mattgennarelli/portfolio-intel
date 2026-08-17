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
    """Tickers with None values get skipped; valid neighbors still get z-scores
    once the bucket has at least MIN_VALID_VALUES (currently 2) observations.

    Single-sector buckets under MIN_SECTOR_SIZE fold into the global cohort, so
    here we provide three valid tickers + one missing-value ticker — the missing
    one yields no z-score, the other three normalize against each other.
    """
    features = {
        "AAA": {"pe_ttm": 10},
        "BBB": {"pe_ttm": None},
        "CCC": {"pe_ttm": 25},
        "DDD": {"pe_ttm": 40},
    }
    sectors = {t: "Tech" for t in features}  # under MIN_SECTOR_SIZE → global bucket
    out = normalize_subfactors(features, sectors)
    assert "pe_ttm" in out["AAA"]
    assert "pe_ttm" in out["CCC"]
    assert "pe_ttm" in out["DDD"]
    assert "pe_ttm" not in out["BBB"]


def test_normalize_drops_feature_when_below_min_valid_values():
    """A bucket with only one valid observation can't be z-scored meaningfully."""
    features = {
        "AAA": {"pe_ttm": 10},
        "BBB": {"pe_ttm": None},
    }
    sectors = {"AAA": "Tech", "BBB": "Tech"}
    out = normalize_subfactors(features, sectors)
    # Only 1 valid obs across the universe → feature dropped for everyone.
    assert "pe_ttm" not in out["AAA"]
    assert "pe_ttm" not in out["BBB"]
