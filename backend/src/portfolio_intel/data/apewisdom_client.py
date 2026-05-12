"""ApeWisdom — free Reddit mention aggregation across investing subreddits.

Phase 2 narrative anomaly detection. No API key required.
"""

from __future__ import annotations

import logging
from typing import Any

from .base import DataClient, http_client, with_retries

log = logging.getLogger(__name__)

BASE_URL = "https://apewisdom.io/api/v1.0"


class ApeWisdomClient(DataClient):
    name = "apewisdom"

    @with_retries(attempts=2)
    def get_mentions(self, *, filter_name: str = "all-stocks", page: int = 1) -> list[dict[str, Any]]:
        """Return list of {ticker, mentions, mentions_24h_ago, rank, ...} for the latest snapshot."""
        with http_client() as c:
            r = c.get(f"{BASE_URL}/filter/{filter_name}/page/{page}")
            if r.status_code != 200:
                return []
            data = r.json() or {}
        return data.get("results", [])

    def find_ticker(self, ticker: str, *, filter_name: str = "all-stocks") -> dict[str, Any] | None:
        for page in range(1, 6):
            for row in self.get_mentions(filter_name=filter_name, page=page):
                if row.get("ticker") == ticker:
                    return row
        return None
