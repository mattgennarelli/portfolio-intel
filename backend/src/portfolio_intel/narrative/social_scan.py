"""Phase 2: continuous cheap social signal scan across the universe (ApeWisdom, GDELT)."""

from __future__ import annotations

from typing import Any

from ..data.apewisdom_client import ApeWisdomClient
from ..data.gdelt_client import GDELTClient


def scan_social_mentions(tickers: list[str]) -> list[dict[str, Any]]:
    apw = ApeWisdomClient()
    apw_data = apw.get_mentions()
    gdelt = GDELTClient()
    out = []
    for ticker in tickers:
        apw_row = next((r for r in apw_data if r.get("ticker") == ticker), None)
        gdelt_series = gdelt.get_mention_volume(ticker, days=14)
        out.append({"ticker": ticker, "reddit": apw_row, "gdelt": gdelt_series})
    return out
