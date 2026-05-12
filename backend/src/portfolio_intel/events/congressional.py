"""Detect congressional trades on a ticker (Quiver-backed). Phase 1.5+."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..data.quiver_client import QuiverClient

log = logging.getLogger(__name__)


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    q = QuiverClient()
    trades = q.get_congressional_trades(ticker, since=since.date())
    out: list[dict[str, Any]] = []
    for t in trades:
        try:
            occurred = datetime.strptime(t.get("TransactionDate", ""), "%Y-%m-%d")
        except ValueError:
            continue
        if occurred < since:
            continue
        side = t.get("Transaction", "").lower()
        is_buy = "purchase" in side or "buy" in side
        out.append(
            {
                "event_type": "congressional_trade_buy" if is_buy else "congressional_trade_sell",
                "occurred_at": occurred,
                "source": "quiver",
                "source_url": None,
                "materiality_score": 0.45,
                "raw_data": t,
            }
        )
    return out
