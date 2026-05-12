"""Detect insider transactions (Form 4) above materiality threshold.

Phase 1 detection is presence-based — a Form 4 filing within window is logged with
modest materiality. Phase 2 parses the XML for transaction size vs. holdings.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..data.edgar_client import EdgarClient

log = logging.getLogger(__name__)


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    edgar = EdgarClient()
    filings = edgar.get_form4_recent(ticker, since=since.date())
    out: list[dict[str, Any]] = []
    for f in filings:
        try:
            occurred = datetime.fromisoformat(f.get("filed_at", "")) if f.get("filed_at") else None
        except ValueError:
            occurred = None
        if not occurred or occurred < since:
            continue
        out.append(
            {
                "event_type": "insider_sale_significant",
                "occurred_at": occurred,
                "source": "edgar",
                "source_url": f.get("url"),
                "materiality_score": 0.4,
                "raw_data": f,
            }
        )
    return out
