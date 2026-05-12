"""Detect analyst rating changes and price-target moves."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from ..data.finnhub_client import FinnhubClient

log = logging.getLogger(__name__)

PT_MOVE_TRIGGER_PCT = 15.0


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    fh = FinnhubClient()
    out: list[dict[str, Any]] = []

    trends = fh.get_recommendation_trends(ticker)
    if len(trends) >= 2:
        latest = trends[0]
        prior = trends[1]
        delta = (latest.get("strongBuy", 0) + latest.get("buy", 0)) - (prior.get("strongBuy", 0) + prior.get("buy", 0))
        if delta > 1:
            out.append(
                {
                    "event_type": "analyst_upgrade",
                    "occurred_at": datetime.strptime(latest.get("period", "1970-01-01"), "%Y-%m-%d"),
                    "source": "finnhub",
                    "source_url": None,
                    "materiality_score": 0.6,
                    "raw_data": {"latest": latest, "prior": prior},
                }
            )
        elif delta < -1:
            out.append(
                {
                    "event_type": "analyst_downgrade",
                    "occurred_at": datetime.strptime(latest.get("period", "1970-01-01"), "%Y-%m-%d"),
                    "source": "finnhub",
                    "source_url": None,
                    "materiality_score": 0.6,
                    "raw_data": {"latest": latest, "prior": prior},
                }
            )

    pt = fh.get_price_target(ticker)
    if pt:
        target = pt.get("targetMean")
        last = pt.get("lastPrice")
        if target is not None and last not in (None, 0):
            implied = (float(target) / float(last) - 1.0) * 100
            if implied > PT_MOVE_TRIGGER_PCT:
                out.append(
                    {
                        "event_type": "pt_change_up",
                        "occurred_at": datetime.utcnow(),
                        "source": "finnhub",
                        "source_url": None,
                        "materiality_score": 0.5,
                        "raw_data": pt,
                    }
                )
            elif implied < -PT_MOVE_TRIGGER_PCT:
                out.append(
                    {
                        "event_type": "pt_change_down",
                        "occurred_at": datetime.utcnow(),
                        "source": "finnhub",
                        "source_url": None,
                        "materiality_score": 0.5,
                        "raw_data": pt,
                    }
                )
    return out
