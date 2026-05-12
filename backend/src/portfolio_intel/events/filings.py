"""Detect material SEC filings: 10-K, 10-Q, 8-K with material item types, Form 4."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from ..constants import MATERIAL_8K_ITEMS
from ..data.edgar_client import EdgarClient

log = logging.getLogger(__name__)


def detect(ticker: str, *, since: datetime) -> list[dict[str, Any]]:
    edgar = EdgarClient()
    out: list[dict[str, Any]] = []
    for filing in edgar.get_recent_filings(ticker, since=since.date()):
        form = filing.get("form")
        filed_at_str = filing.get("filed_at")
        if not filed_at_str:
            continue
        try:
            filed_at = datetime.fromisoformat(filed_at_str)
        except ValueError:
            try:
                filed_at = datetime.strptime(filed_at_str, "%Y-%m-%d")
            except ValueError:
                continue
        if filed_at < since:
            continue
        event_type = _form_to_event_type(form, filing.get("items"))
        if event_type is None:
            continue
        materiality = _materiality(form, filing.get("items"))
        out.append(
            {
                "event_type": event_type,
                "occurred_at": filed_at,
                "source": "edgar",
                "source_url": filing.get("url"),
                "materiality_score": materiality,
                "raw_data": filing,
            }
        )
    return out


def _form_to_event_type(form: str | None, items: Any) -> str | None:
    if form is None:
        return None
    if form == "10-K":
        return "filing_10k"
    if form == "10-Q":
        return "filing_10q"
    if form == "4":
        return "filing_form4"
    if form == "8-K":
        if isinstance(items, str):
            item_list = [s.strip() for s in items.split(",")]
        elif isinstance(items, list):
            item_list = items
        else:
            return "filing_8k"
        for it in item_list:
            for m in MATERIAL_8K_ITEMS:
                if it.startswith(m):
                    return "filing_8k"
        return None
    return None


def _materiality(form: str | None, items: Any) -> float:
    if form == "10-K":
        return 0.9
    if form == "10-Q":
        return 0.7
    if form == "8-K":
        return 0.6
    if form == "4":
        return 0.4
    return 0.3
