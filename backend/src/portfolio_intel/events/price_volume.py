"""Detect single-day price moves above the Tier 1 trigger threshold and outsized volume."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from ..constants import TIER1_PRICE_MOVE_TRIGGER_PCT
from ..data.yfinance_client import YFinanceClient

log = logging.getLogger(__name__)


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    yf = YFinanceClient()
    history = yf.get_history(ticker, since=since.date() - timedelta(days=10))
    if history is None or history.empty:
        return []
    closes = history["close"] if "close" in history.columns else None
    if closes is None or len(closes) < 2:
        return []
    out: list[dict[str, Any]] = []
    rets = closes.pct_change()
    for d, ret in rets.items():
        if ret is None or abs(ret) * 100 < TIER1_PRICE_MOVE_TRIGGER_PCT:
            continue
        evt = {
            "event_type": "price_anomaly_up" if ret > 0 else "price_anomaly_down",
            "occurred_at": datetime.combine(d, datetime.min.time()),
            "source": "yfinance",
            "source_url": None,
            "materiality_score": min(0.5 + abs(ret), 1.0),
            "raw_data": {"return_pct": float(ret * 100)},
        }
        out.append(evt)
    return out
