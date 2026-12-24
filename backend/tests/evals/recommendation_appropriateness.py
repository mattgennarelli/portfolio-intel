"""Disagreement flag appropriateness."""

from __future__ import annotations

import re
from typing import Any

from portfolio_intel.constants import RECOMMENDATION_BUCKETS_ORDER


def check_disagreement_flag(thesis: dict[str, Any], expects_disagreement: bool) -> bool:
    flagged = bool(thesis.get("llm_disagreement"))
    return flagged == expects_disagreement


def check_disagreement_names_bucket(thesis: dict[str, Any], factor_bucket: str) -> bool:
    """A flagged disagreement must open with a bucket other than the model's."""
    text = thesis.get("llm_disagreement")
    if not text:
        return True
    buckets = "|".join(sorted(RECOMMENDATION_BUCKETS_ORDER, key=len, reverse=True))
    match = re.match(rf"\W*({buckets})\b", text)
    return bool(match) and match[1] != factor_bucket
