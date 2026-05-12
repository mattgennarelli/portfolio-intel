"""News spike detection (raw count anomaly handled by anomaly scanner; this module is the fetch+store layer)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from psycopg.types.json import Json

from ..data.finnhub_client import FinnhubClient
from ..db.client import get_db

log = logging.getLogger(__name__)


def fetch_and_store(ticker: str, *, days: int = 7) -> int:
    fh = FinnhubClient()
    since = datetime.utcnow().date() - timedelta(days=days)
    articles = fh.get_company_news(ticker, since=since)
    n = 0
    with get_db() as conn:
        with conn.cursor() as cur:
            for a in articles:
                if not a.get("url"):
                    continue
                cur.execute(
                    """
                    INSERT INTO news_articles (ticker, published_at, source, headline, url, summary, raw_data)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (url) DO NOTHING
                    """,
                    (
                        ticker,
                        a.get("published_at") or datetime.utcnow(),
                        a.get("source"),
                        a.get("headline"),
                        a.get("url"),
                        a.get("summary"),
                        Json(a.get("raw")),
                    ),
                )
                n += 1
    return n
