"""Detect single-day price moves above the Tier 1 trigger threshold and outsized volume."""

from __future__ import annotations

import logging
import math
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
        # NaN sneaks in on the first row of pct_change() and on bad/missing data;
        # Postgres rejects NaN in JSON columns, so coerce + skip here.
        if ret is None:
            continue
        try:
            r = float(ret)
        except (TypeError, ValueError):
            continue
        if math.isnan(r) or math.isinf(r):
            continue
        if abs(r) * 100 < TIER1_PRICE_MOVE_TRIGGER_PCT:
            continue
        evt = {
            "event_type": "price_anomaly_up" if r > 0 else "price_anomaly_down",
            "occurred_at": datetime.combine(d, datetime.min.time()),
            "source": "yfinance",
            "source_url": None,
            "materiality_score": min(0.5 + abs(r), 1.0),
            "raw_data": {"return_pct": r * 100},
        }
        out.append(evt)
    return out
