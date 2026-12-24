"""Unit tests for LLM cost estimation."""

from __future__ import annotations

import pytest

from portfolio_intel.llm.cost_tracker import BATCH_DISCOUNT, estimate_cost


def test_sonnet_pricing_no_cache():
    cost = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=1000,
        output_tokens=500,
        cached_input_tokens=0,
    )
    assert cost == pytest.approx(0.001 * 3 + 0.0005 * 15, rel=1e-3)


def test_cache_reads_are_added_not_subtracted_from_input():
    """The API's `input_tokens` already excludes cached tokens."""
    cost = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=515, output_tokens=1000, cached_input_tokens=1061,
    )
    assert cost == pytest.approx((515 * 3 + 1061 * 0.30 + 1000 * 15) / 1e6, abs=1e-6)


def test_cache_writes_cost_more_than_input():
    cost = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=515, output_tokens=1000, cached_input_tokens=0, cache_write_tokens=2539,
    )
    assert cost == pytest.approx((515 * 3 + 2539 * 3.75 + 1000 * 15) / 1e6, abs=1e-6)


def test_batch_halves_cost():
    full = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=1000, output_tokens=500, cached_input_tokens=0,
    )
    batched = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=1000, output_tokens=500, cached_input_tokens=0, batch=True,
    )
    assert batched == pytest.approx(full * BATCH_DISCOUNT)
