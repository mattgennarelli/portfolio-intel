"""Per-call cost tracking + daily soft alert + hard stop.

List-price USD per 1M tokens. Adjust here when Anthropic publishes new pricing.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from psycopg.types.json import Json

from ..config import get_settings
from ..db.client import get_db

log = logging.getLogger(__name__)

PRICING_PER_1M = {
    "claude-haiku-4-5-20251001": {"input": 1.0, "cached_input": 0.10, "output": 5.0},
    "claude-sonnet-4-6": {"input": 3.0, "cached_input": 0.30, "output": 15.0},
    "claude-opus-4-7": {"input": 15.0, "cached_input": 1.50, "output": 75.0},
}
BATCH_DISCOUNT = 0.5


def estimate_cost(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int,
    batch: bool = False,
) -> float:
    p = PRICING_PER_1M.get(model)
    if not p:
        log.warning("unknown model for pricing: %s — assuming Sonnet rates", model)
        p = PRICING_PER_1M["claude-sonnet-4-6"]
    fresh_in = max(input_tokens - cached_input_tokens, 0)
    cost = (
        (fresh_in * p["input"] / 1_000_000)
        + (cached_input_tokens * p["cached_input"] / 1_000_000)
        + (output_tokens * p["output"] / 1_000_000)
    )
    if batch:
        cost *= BATCH_DISCOUNT
    return round(cost, 6)


def log_cost(
    *,
    purpose: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int,
    cost_usd: float,
    batch_api: bool,
    latency_ms: int | None,
    ticker: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    try:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO llm_costs (purpose, model, ticker, input_tokens, output_tokens,
                                       cached_input_tokens, cost_usd, batch_api, latency_ms, metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    purpose,
                    model,
                    ticker,
                    input_tokens,
                    output_tokens,
                    cached_input_tokens,
                    cost_usd,
                    batch_api,
                    latency_ms,
                    Json(metadata) if metadata else None,
                ),
            )
    except Exception as exc:  # noqa: BLE001
        log.warning("llm_costs insert failed: %s", exc)


def todays_total_usd() -> float:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(SUM(cost_usd), 0) AS total
                FROM llm_costs
                WHERE occurred_at >= date_trunc('day', now())
                """
            )
            row = cur.fetchone()
    return float(row["total"]) if row else 0.0


def assert_within_budget() -> None:
    """Raise if today's running cost exceeds the hard limit."""
    s = get_settings()
    total = todays_total_usd()
    if total >= s.daily_llm_cost_hard_limit_usd:
        raise RuntimeError(
            f"Daily LLM cost ${total:.2f} >= hard limit ${s.daily_llm_cost_hard_limit_usd:.2f}; refusing further calls"
        )
