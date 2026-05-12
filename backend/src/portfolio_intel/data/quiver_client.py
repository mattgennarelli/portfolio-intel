"""Quiver Quant wrapper — congressional trades, government contracts, lobbying.

Hobbyist tier $30/mo. Defer activation to Phase 1.5.
Without an API key the client returns empty lists — non-fatal so Phase 1 jobs can run.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from ..config import get_settings
from .base import DataClient, http_client, with_retries

log = logging.getLogger(__name__)

BASE_URL = "https://api.quiverquant.com/beta"


class QuiverClient(DataClient):
    name = "quiver"

    def __init__(self) -> None:
        settings = get_settings()
        self._key = settings.quiver_api_key
        self._enabled = bool(self._key)
        if not self._enabled:
            log.info("Quiver disabled (no API key) — returning empty results")

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key}", "Accept": "application/json"}

    @with_retries(attempts=3)
    def get_congressional_trades(self, ticker: str, since: date | None = None) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        since = since or (datetime.utcnow().date() - timedelta(days=180))
        with http_client(headers=self._headers()) as c:
            r = c.get(f"{BASE_URL}/historical/congresstrading/{ticker}")
            if r.status_code != 200:
                return []
            data = r.json()
        return [
            row for row in data
            if datetime.strptime(row.get("TransactionDate", "1970-01-01"), "%Y-%m-%d").date() >= since
        ]

    @with_retries(attempts=3)
    def get_government_contracts(self, ticker: str) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        with http_client(headers=self._headers()) as c:
            r = c.get(f"{BASE_URL}/historical/govcontractsall/{ticker}")
            if r.status_code != 200:
                return []
            return r.json()
