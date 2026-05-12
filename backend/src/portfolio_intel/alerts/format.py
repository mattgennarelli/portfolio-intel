"""Format an aggregated cluster of events into a Telegram-friendly message."""

from __future__ import annotations

from typing import Any

EMOJI_BY_SEVERITY = {"info": "ℹ️", "low": "•", "medium": "⚠️", "high": "🚨", "critical": "🔥"}


def format_cluster_message(
    *,
    ticker: str,
    severity: str,
    likely_driver: str | None,
    events: list[dict[str, Any]],
    thesis_headline: str | None = None,
    recommendation: str | None = None,
    composite_zscore: float | None = None,
) -> str:
    header = f"{EMOJI_BY_SEVERITY.get(severity, '•')} ${ticker}  [{severity.upper()}]"
    parts: list[str] = [header]
    if recommendation:
        parts.append(f"Recommendation: {recommendation}")
        if composite_zscore is not None:
            parts[-1] += f"  (z={composite_zscore:+.2f})"
    if likely_driver:
        parts.append(f"Likely driver: {likely_driver}")
    if thesis_headline:
        parts.append(f"Thesis: {thesis_headline}")
    if events:
        parts.append("Signals:")
        for e in events[:6]:
            t = e.get("event_type", "")
            mat = e.get("materiality_score") or 0
            url = e.get("source_url")
            line = f"  - {t}  m={float(mat):.2f}"
            if url:
                line += f"\n    {url}"
            parts.append(line)
        if len(events) > 6:
            parts.append(f"  ... and {len(events) - 6} more")
    return "\n".join(parts)
