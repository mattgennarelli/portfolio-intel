"""Reconcile system thesis with user overlay (overrides) into a working thesis surface.

The reconciled view is computed at read time, not stored separately — the system thesis
is in `theses` and the user overlay is in `user_ticker_overrides`. The dashboard merges them.
"""

from __future__ import annotations

from typing import Any


def reconciled_view(
    system_thesis: dict[str, Any], override: dict[str, Any] | None
) -> dict[str, Any]:
    if not override:
        return system_thesis | {"reconciled": False}
    return {
        **system_thesis,
        "user_thesis_overlay": override.get("thesis_override"),
        "user_conviction_override": override.get("conviction_override"),
        "user_thesis_break_conditions": override.get("thesis_break_conditions") or [],
        "reconciled": True,
    }
