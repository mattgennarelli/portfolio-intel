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


_MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
_DATE_RE = re.compile(
    rf"\b{_MONTHS}\.?\s+\d{{1,4}}\b|\b(?:FY\s?)?20\d\d\b|\bFY\s?\d\d\b|\bQ[1-4]\b|\b[1-4]Q\d\d\b|\b\d{{4}}-\d\d-\d\d\b"
)
# Digits that name something and measure nothing: filing items and forms, product names.
_IDENTIFIER_RE = re.compile(
    r"\bItem\s+\d+\.\d+|\b\d{1,2}-[KQ]\b|\bForm\s+\d+\b|\b(?!US\$)[A-Za-z]+-?\d[\w.-]*", re.IGNORECASE
)
_SPELLED = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
    r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)"
)
_UNITS = (
    r"(?:days?|weeks?|months?|quarters?|years?|percent|percentage points?|points?|basis points?|bps|"
    r"million|billion|trillion|thousand|times)"
)
_SPELLED_QUANTITY_RE = re.compile(
    rf"\b{_SPELLED}(?:[- ]{_SPELLED})?[- ](?:(?:consecutive|straight|more|full|fiscal|calendar|trading|business)[- ])?{_UNITS}\b",
    re.IGNORECASE,
)


def is_measurable(condition: str) -> bool:
    """True if the condition contains a quantity or a date."""
    if _DATE_RE.search(condition) or _SPELLED_QUANTITY_RE.search(condition):
        return True
    return re.search(r"\d", _IDENTIFIER_RE.sub(" ", condition)) is not None


def check_measurable_break_conditions(thesis: dict[str, Any]) -> bool:
    conditions = thesis.get("thesis_break_conditions") or []
    return bool(conditions) and all(is_measurable(c or "") for c in conditions)
