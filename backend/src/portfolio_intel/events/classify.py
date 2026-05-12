"""Materiality scoring for ad-hoc news classification using Haiku.

Used by the news pipeline to decide which articles are worth surfacing in the thesis context.
Phase 1: heuristic keyword scoring. Phase 2: Haiku-classified.
"""

from __future__ import annotations

import logging
import re
from typing import Any

log = logging.getLogger(__name__)

MATERIAL_KEYWORDS = {
    "earnings", "guidance", "acquisition", "merger", "buyback",
    "investigation", "lawsuit", "recall", "fda", "approval",
    "contract", "downgrade", "upgrade", "ceo", "cfo", "resigns",
    "appoint", "ipo", "spinoff", "split", "dividend",
    "bankruptcy", "layoff", "restructuring",
}


def heuristic_materiality(text: str | None) -> float:
    if not text:
        return 0.0
    lower = text.lower()
    hits = sum(1 for kw in MATERIAL_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lower))
    return min(0.2 + 0.1 * hits, 0.9)
