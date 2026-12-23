"""Sector names and the sector → ETF mapping."""

from __future__ import annotations

from ..constants import DEFAULT_SECTOR_ETF, SECTOR_ETF_MAP


def etf_for_sector(sector: str | None) -> str:
    if not sector:
        return DEFAULT_SECTOR_ETF
    return SECTOR_ETF_MAP.get(sector, DEFAULT_SECTOR_ETF)


def normalize_sector(raw: str | None) -> str | None:
    """Normalize various sector strings to GICS canonical names used in SECTOR_ETF_MAP."""
    if not raw:
        return None
    aliases = {
        "Technology": "Information Technology",
        "Tech": "Information Technology",
        "Communications": "Communication Services",
        "Telecom": "Communication Services",
        "Healthcare": "Health Care",
        "Consumer Cyclical": "Consumer Discretionary",
        "Consumer Defensive": "Consumer Staples",
        "Basic Materials": "Materials",
        "Financial Services": "Financials",
    }
    return aliases.get(raw, raw)
