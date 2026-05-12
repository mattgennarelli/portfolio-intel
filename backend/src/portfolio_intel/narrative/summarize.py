"""Phase 2: summarize narrative themes for thesis context injection."""

from __future__ import annotations

from typing import Any


def render_summary_for_thesis(narrative: dict[str, Any]) -> str:
    themes = narrative.get("themes") or []
    if not themes:
        return narrative.get("raw") or ""
    lines = []
    for t in themes:
        lines.append(f"- {t.get('name')}: {t.get('summary')} (n={t.get('example_count')})")
    return "Narrative themes:\n" + "\n".join(lines)
