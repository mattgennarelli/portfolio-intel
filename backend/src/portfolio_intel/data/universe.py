"""Universe ingestion — pull SEC company tickers JSON, enrich with yfinance, write to DB.

The SEC publishes the canonical mapping at https://www.sec.gov/files/company_tickers.json.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable

from ..config import get_settings
from ..db.repositories import tickers as ticker_repo
from .base import DataClient, http_client, with_retries
from .yfinance_client import YFinanceClient

log = logging.getLogger(__name__)

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


class UniverseClient(DataClient):
    name = "universe"

    def __init__(self) -> None:
        settings = get_settings()
        self._headers = {"User-Agent": settings.edgar_user_agent}
        self._yf = YFinanceClient()

    @with_retries(attempts=3)
    def fetch_sec_universe(self) -> list[dict[str, Any]]:
        """Pull the SEC ticker → CIK mapping. Returns ~10k entries; we filter downstream."""
        with http_client(headers=self._headers) as c:
            r = c.get(SEC_TICKERS_URL)
            r.raise_for_status()
            data = r.json()
        out: list[dict[str, Any]] = []
        for row in data.values():
            ticker = row.get("ticker")
            if not ticker:
                continue
            out.append(
                {
                    "ticker": ticker.upper(),
                    "name": row.get("title"),
                    "cik": str(row.get("cik_str", "")).zfill(10),
                }
            )
        return out

    def enrich_with_yfinance(self, rows: Iterable[dict[str, Any]], *, limit: int | None = None) -> list[dict[str, Any]]:
        """Augment with sector/industry/market cap from yfinance. Slow — not for full universe daily."""
        out: list[dict[str, Any]] = []
        for i, row in enumerate(rows):
            if limit and i >= limit:
                break
            try:
                info = self._yf.get_info(row["ticker"])
            except Exception as exc:  # noqa: BLE001
                log.warning("yfinance enrich failed for %s: %s", row["ticker"], exc)
                info = {}
            out.append({**row, **info})
        return out

    def seed_universe(self, *, max_tickers: int | None = 3000, enrich_top_n: int = 0) -> int:
        """Pull SEC universe, optionally enrich top-N with sector data, write to DB.

        Returns number of tickers upserted.
        """
        rows = self.fetch_sec_universe()
        if max_tickers:
            rows = rows[:max_tickers]
        if enrich_top_n > 0:
            rows = self.enrich_with_yfinance(rows, limit=enrich_top_n) + rows[enrich_top_n:]
        return ticker_repo.bulk_upsert(rows)
