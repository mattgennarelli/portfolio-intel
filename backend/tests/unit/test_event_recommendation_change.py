"""Unit tests for recommendation_change event suppression rules."""

from __future__ import annotations

from portfolio_intel.events.recommendation_change import _is_meaningful_change  # noqa: PLC2701


def test_hold_to_add_is_state_change_not_meaningful():
    assert _is_meaningful_change("HOLD", "ADD") is False
    assert _is_meaningful_change("ADD", "HOLD") is False


def test_buy_to_sell_is_meaningful():
    assert _is_meaningful_change("BUY", "SELL") is True


def test_hold_to_avoid_is_meaningful():
    assert _is_meaningful_change("HOLD", "AVOID") is True


def test_unknown_buckets_treated_as_meaningful():
    assert _is_meaningful_change("UNKNOWN", "BUY") is True
