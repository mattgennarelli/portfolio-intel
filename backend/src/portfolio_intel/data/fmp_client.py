"""Financial Modeling Prep wrapper — full historical fundamentals, earnings transcripts.

Phase 2: Starter tier $22/mo. Without an API key the client returns empty results.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import get_settings
from .base import DataClient, http_client, with_retries

log = logging.getLogger(__name__)

BASE_URL = "https://financialmodelingprep.com/api/v3"


class FMPClient(DataClient):
    name = "fmp"

    def __init__(self) -> None:
        settings = get_settings()
        self._key = settings.fmp_api_key
        self._enabled = bool(self._key)
        if not self._enabled:
            log.info("FMP disabled (no API key) — returning empty results")

    def _params(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        p = {"apikey": self._key}
        if extra:
            p.update(extra)
        return p

    @with_retries(attempts=3)
    def get_historical_fundamentals(
        self, ticker: str, *, statement: str = "income-statement", years: int = 5
    ) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        with http_client() as c:
            r = c.get(
                f"{BASE_URL}/{statement}/{ticker}",
                params=self._params({"limit": years * 4, "period": "quarter"}),
            )
            if r.status_code != 200:
                return []
            return r.json() or []

    @with_retries(attempts=3)
    def get_earnings_transcript(self, ticker: str, *, year: int, quarter: int) -> str | None:
        if not self._enabled:
            return None
        with http_client() as c:
            r = c.get(
                f"{BASE_URL}/earning_call_transcript/{ticker}",
                params=self._params({"year": year, "quarter": quarter}),
            )
            if r.status_code != 200:
                return None
            data = r.json() or []
            if not data:
                return None
            return data[0].get("content")
