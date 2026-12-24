"""EDGAR wrapper via edgartools — filings, Form 4 insider transactions, item types."""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta
from typing import Any

from ..config import get_settings
from ..constants import MATERIAL_8K_ITEMS
from .base import DataClient

log = logging.getLogger(__name__)


class EdgarClient(DataClient):
    name = "edgar"

    def __init__(self) -> None:
        settings = get_settings()
        if "@" not in settings.edgar_user_agent:
            log.warning("EDGAR_USER_AGENT has no contact address; SEC may refuse requests with a 403")
        # edgartools reads identity from env or set_identity()
        os.environ.setdefault("EDGAR_IDENTITY", settings.edgar_user_agent)
        try:
            from edgar import set_identity
            set_identity(settings.edgar_user_agent)
        except Exception as exc:
            log.warning("edgartools set_identity failed: %s", exc)

    def get_recent_filings(
        self, ticker: str, *, types: list[str] | None = None, since: date | None = None
    ) -> list[dict[str, Any]]:
        """Return recent filings for a ticker.

        types: list like ['8-K', '10-K', '10-Q'] — defaults to all material.
        """
        try:
            from edgar import Company
        except ImportError:
            log.error("edgartools not installed")
            return []
        types = types or ["8-K", "10-K", "10-Q", "4"]
        since = since or (datetime.utcnow().date() - timedelta(days=180))
        try:
            company = Company(ticker)
            filings = company.get_filings(form=types)
        except Exception as exc:
            log.warning("edgar filings fetch failed for %s: %s", ticker, exc)
            return []
        out: list[dict[str, Any]] = []
        for f in filings:
            try:
                filed_at = f.filing_date if hasattr(f, "filing_date") else None
                if filed_at and filed_at < since:
                    continue
                out.append(
                    {
                        "ticker": ticker,
                        "form": getattr(f, "form", None),
                        "filed_at": filed_at.isoformat() if filed_at else None,
                        "accession_number": getattr(f, "accession_number", None),
                        "url": getattr(f, "filing_url", None) or getattr(f, "url", None),
                        "items": getattr(f, "items", None),
                        "description": getattr(f, "primary_document_description", None),
                    }
                )
            except Exception as exc:
                log.warning("edgar filing parse failed: %s", exc)
                continue
        return out

    def get_8k_with_material_items(
        self, ticker: str, *, since: date | None = None
    ) -> list[dict[str, Any]]:
        """Return only 8-K filings whose items intersect MATERIAL_8K_ITEMS."""
        filings = self.get_recent_filings(ticker, types=["8-K"], since=since)
        out: list[dict[str, Any]] = []
        for f in filings:
            items = f.get("items") or []
            if isinstance(items, str):
                items = [s.strip() for s in items.split(",")]
            material = [i for i in items if any(i.startswith(m) for m in MATERIAL_8K_ITEMS)]
            if material:
                f["material_items"] = material
                out.append(f)
        return out

    def get_form4_recent(self, ticker: str, *, since: date | None = None) -> list[dict[str, Any]]:
        """Recent Form 4 (insider transactions). Light parse — full Form 4 XML parsing is in Phase 2."""
        return self.get_recent_filings(ticker, types=["4"], since=since)

    def get_filing_text(self, accession_number: str) -> str | None:
        """Best-effort text extraction for a specific filing.

        Used by Tier 1 thesis context build for quoting and citation.
        """
        try:
            from edgar import find
            f = find(accession_number)
            if f is None:
                return None
            return f.text() if hasattr(f, "text") else None
        except Exception as exc:
            log.warning("filing text fetch failed: %s", exc)
            return None
