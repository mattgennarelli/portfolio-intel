"""Map event types and recommendation deltas to alert severities."""

from __future__ import annotations

from typing import Iterable


SEVERITY_BY_EVENT_TYPE: dict[str, str] = {
    "recommendation_change": "high",
    "thesis_break_triggered": "critical",
    "earnings_beat": "high",
    "earnings_miss": "high",
    "filing_8k": "high",
    "filing_10k": "medium",
    "filing_10q": "medium",
    "drift_alert": "medium",
    "analyst_upgrade": "medium",
    "analyst_downgrade": "medium",
    "pt_change_up": "medium",
    "pt_change_down": "medium",
    "price_anomaly_up": "medium",
    "price_anomaly_down": "medium",
    "insider_sale_significant": "medium",
    "insider_buy_significant": "medium",
    "congressional_trade_buy": "low",
    "congressional_trade_sell": "low",
    "news_spike": "low",
    "social_mention_spike": "low",
}

SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def severity_for_event_types(event_types: Iterable[str]) -> str:
    levels = [SEVERITY_BY_EVENT_TYPE.get(t, "info") for t in event_types]
    if not levels:
        return "info"
    return max(levels, key=lambda s: SEVERITY_RANK[s])
