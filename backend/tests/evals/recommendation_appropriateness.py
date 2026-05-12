"""Disagreement flag appropriateness."""

from __future__ import annotations

from typing import Any


def check_disagreement_flag(thesis: dict[str, Any], expects_disagreement: bool) -> bool:
    flagged = bool(thesis.get("llm_disagreement"))
    return flagged == expects_disagreement
