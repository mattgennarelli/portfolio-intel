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


def test_caching_reduces_cost():
    no_cache = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=10_000, output_tokens=500, cached_input_tokens=0,
    )
    with_cache = estimate_cost(
        model="claude-sonnet-4-6",
        input_tokens=10_000, output_tokens=500, cached_input_tokens=9_000,
    )
    assert with_cache < no_cache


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
