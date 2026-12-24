"""Check that portfolio weights a thesis states match the ones it was given."""

from __future__ import annotations

import re
from typing import Any

TOLERANCE_PP = 0.5
_TEXT_FIELDS = ("headline", "bull_case", "bear_case", "narrative", "what_changed_since_last", "llm_disagreement")

_NUM = r"(?P<n>\d{1,3}(?:\.\d+)?)\s?%"
_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        _NUM + r"[\s-]+(?:(?:current|target|portfolio|single[- ]position|position)\s+)?"
        r"(?:weight(?:ing)?|position|allocation|target|cap\b|limit\b|of (?:the |your )?(?:portfolio|book|account|invested|holdings))",
        r"(?:weight(?:ing|ed)?|position(?: size)?|allocation|cap|limit)\b(?:\s+(?:is|of|at|to|stands|sits|now|currently))*"
        r"\s*(?:~|about |roughly |approximately |nearly )?" + _NUM,
        r"(?:currently|now)\s+(?:at\s+)?(?:~|about |roughly |approximately )?" + _NUM,
    )
]
_WEIGHT_WORDS = re.compile(r"weight|position|portfolio|allocation|\bcap\b", re.IGNORECASE)


def _kind(sentence: str, start: int, end: int) -> str:
    before = sentence[max(0, start - 30) : start].lower()
    after = sentence[end : end + 30].lstrip(" %").lower()
    if re.match(r"[\s-]*(?:single[- ]position\s+|position\s+)?(?:cap|limit|max)", after) or re.search(
        r"(?:cap|limit|maximum)\s*(?:of|is|at)?\s*$", before
    ):
        return "cap"
    if re.match(r"[\s-]*target", after) or re.search(r"target[^%]{0,20}$", before):
        return "target"
    return "current"


def weight_errors(
    thesis: dict[str, Any], *, current: float | None, target: float | None, cap: float | None = None
) -> list[str]:
    """Return one message for each stated weight that disagrees with the input."""
    given = {"current": current, "target": target, "cap": cap}
    errors: dict[tuple[str, float], str] = {}
    for field in _TEXT_FIELDS:
        for sentence in re.split(r"(?<=[.;!?])\s+", thesis.get(field) or ""):
            if not _WEIGHT_WORDS.search(sentence):
                continue
            for pattern in _PATTERNS:
                for match in pattern.finditer(sentence):
                    stated = float(match["n"])
                    kind = _kind(sentence, match.start("n"), match.end("n"))
                    expected = given[kind]
                    if expected is not None and abs(stated - expected) > TOLERANCE_PP:
                        errors[(field, stated)] = f"{field}: states {stated:g}% as {kind} weight; input {kind} is {expected:g}%"
    return list(errors.values())
