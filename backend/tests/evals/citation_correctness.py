"""Citation-related checks: presence, source whitelist."""

from __future__ import annotations

from typing import Any


def check_has_citations(thesis: dict[str, Any]) -> bool:
    cites = thesis.get("citations") or []
    return any(c.get("url") for c in cites)


def check_cites_only_provided(thesis: dict[str, Any], provided: list[str]) -> bool:
    if not provided:
        return True
    cites = thesis.get("citations") or []
    cited_urls = {c.get("url") for c in cites if c.get("url")}
    return cited_urls.issubset(set(provided))
