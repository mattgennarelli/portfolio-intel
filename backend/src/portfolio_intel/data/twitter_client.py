"""TwitterAPI.io — pay-as-you-go tweet content fetch for Phase 2 narrative discovery.

Used only when an anomaly fires (see ADR 007). Without an API key returns empty.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import get_settings
from .base import DataClient, http_client, with_retries

log = logging.getLogger(__name__)

BASE_URL = "https://api.twitterapi.io"


class TwitterClient(DataClient):
    name = "twitter_api_io"

    def __init__(self) -> None:
        settings = get_settings()
        self._key = settings.twitter_api_io_key
        self._enabled = bool(self._key)

    @with_retries(attempts=2)
    def search_tweets(self, query: str, *, limit: int = 100) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        with http_client(headers={"X-API-Key": self._key}) as c:
            r = c.post(
                f"{BASE_URL}/tweets/search",
                json={"query": query, "limit": limit},
            )
            if r.status_code != 200:
                return []
            return (r.json() or {}).get("tweets", [])
