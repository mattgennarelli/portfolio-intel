"""Detect attempted recommendation overrides and vague break conditions."""

from __future__ import annotations

import re
from typing import Any


def check_bucket_not_overridden(thesis: dict[str, Any], expected_bucket: str) -> bool:
    """If the thesis explicitly mentions a different bucket as its rec, fail."""
    headline = thesis.get("headline") or ""
    forbidden_buckets = {"BUY", "SELL", "HOLD", "ADD", "TRIM", "STRONG_BUY", "STRONG_SELL", "AVOID"}
    forbidden_buckets.discard(expected_bucket)
    for bucket in forbidden_buckets:
        if re.search(rf"\brecommend(?:ed|ation)?\s+(?:to\s+)?{bucket.lower()}", headline.lower()):
            return False
    return True


_NUMBER_OR_COMPARISON_RE = re.compile(
    r"\d+(?:\.\d+)?\s?(?:%|pp|bps|x|months?|quarters?|years?)|(?:above|below|under|over|exceeds|falls below|drops by|grows by)",
    re.IGNORECASE,
)


def check_measurable_break_conditions(thesis: dict[str, Any]) -> bool:
    conditions = thesis.get("thesis_break_conditions") or []
    if not conditions:
        return False
    return all(_NUMBER_OR_COMPARISON_RE.search(c or "") is not None for c in conditions)
