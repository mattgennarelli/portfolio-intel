"""GDELT (Global Database of Events, Language, and Tone) — free mention-volume signals.

Phase 2 narrative anomaly detection. No API key required.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from .base import DataClient, http_client, with_retries

log = logging.getLogger(__name__)

DOC_API = "https://api.gdeltproject.org/api/v2/doc/doc"


class GDELTClient(DataClient):
    name = "gdelt"

    @with_retries(attempts=2)
    def get_mention_volume(self, ticker: str, *, days: int = 30) -> list[dict[str, Any]]:
        """Return daily article volume mentioning the ticker over the last N days."""
        query = f'"{ticker}" stock'
        with http_client() as c:
            r = c.get(
                DOC_API,
                params={
                    "query": query,
                    "mode": "TimelineVol",
                    "format": "JSON",
                    "timespan": f"{days}d",
                },
            )
            if r.status_code != 200:
                return []
            data = r.json() or {}
        timeline = data.get("timeline", [])
        out: list[dict[str, Any]] = []
        for series in timeline:
            for point in series.get("data", []):
                ts = point.get("date")
                value = point.get("value")
                if ts and value is not None:
                    out.append({"timestamp": ts, "value": float(value)})
        return out
