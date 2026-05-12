"""Finnhub wrapper — news, analyst data, sentiment, EPS estimates.

Free tier provides 60 calls/min. Rate limit handled with retries.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

import finnhub

from ..config import get_settings
from .base import DataClient, with_retries

log = logging.getLogger(__name__)


class FinnhubClient(DataClient):
    name = "finnhub"

    def __init__(self) -> None:
        settings = get_settings()
        self._client = finnhub.Client(api_key=settings.finnhub_api_key)

    @with_retries(attempts=3)
    def get_company_news(self, ticker: str, *, since: date | None = None) -> list[dict[str, Any]]:
        since = since or (datetime.utcnow().date() - timedelta(days=7))
        until = datetime.utcnow().date()
        try:
            articles = self._client.company_news(ticker, _from=since.isoformat(), to=until.isoformat())
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub company_news failed for %s: %s", ticker, exc)
            return []
        return [
            {
                "ticker": ticker,
                "headline": a.get("headline"),
                "source": a.get("source"),
                "url": a.get("url"),
                "summary": a.get("summary"),
                "published_at": datetime.utcfromtimestamp(a.get("datetime", 0)).isoformat() if a.get("datetime") else None,
                "raw": a,
            }
            for a in articles or []
        ]

    @with_retries(attempts=3)
    def get_recommendation_trends(self, ticker: str) -> list[dict[str, Any]]:
        try:
            return self._client.recommendation_trends(ticker) or []
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub recommendation_trends failed for %s: %s", ticker, exc)
            return []

    @with_retries(attempts=3)
    def get_price_target(self, ticker: str) -> dict[str, Any]:
        try:
            return self._client.price_target(ticker) or {}
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub price_target failed for %s: %s", ticker, exc)
            return {}

    @with_retries(attempts=3)
    def get_eps_estimates(self, ticker: str, freq: str = "quarterly") -> dict[str, Any]:
        try:
            return self._client.company_eps_estimates(ticker, freq=freq) or {}
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub eps_estimates failed for %s: %s", ticker, exc)
            return {}

    @with_retries(attempts=3)
    def get_earnings_calendar(self, *, since: date, until: date) -> list[dict[str, Any]]:
        try:
            cal = self._client.earnings_calendar(_from=since.isoformat(), to=until.isoformat())
            return cal.get("earningsCalendar", []) if isinstance(cal, dict) else []
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub earnings_calendar failed: %s", exc)
            return []

    @with_retries(attempts=3)
    def get_news_sentiment(self, ticker: str) -> dict[str, Any]:
        try:
            return self._client.news_sentiment(ticker) or {}
        except Exception as exc:  # noqa: BLE001
            log.warning("finnhub news_sentiment failed for %s: %s", ticker, exc)
            return {}
