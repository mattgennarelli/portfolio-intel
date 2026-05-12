"""Render a markdown report from a validate_runs() result for paste into FAILURES.md."""

from __future__ import annotations

from datetime import date
from typing import Any


def render_markdown(result: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"## {date.today().isoformat()} — Shadow validation: {result['factor_model_version']}")
    status = "**PASSED**" if result["passed"] else "**FAILED**"
    lines.append(f"**Status:** {status}")
    lines.append("")
    lines.append("**Criteria:**")
    for k, v in result["criteria"].items():
        lines.append(f"  - {k}: {'✅' if v else '❌'}")
    lines.append("")
    lines.append("**By bucket:**")
    lines.append("")
    lines.append("| Bucket | n | alpha 30d | alpha 60d | alpha 90d | alpha 180d |")
    lines.append("|---|---|---|---|---|---|")
    for bucket, row in (result.get("by_bucket") or {}).items():
        lines.append(
            f"| {bucket} | {row.get('n', 0)} "
            f"| {_pct(row.get('alpha_30d'))} | {_pct(row.get('alpha_60d'))} "
            f"| {_pct(row.get('alpha_90d'))} | {_pct(row.get('alpha_180d'))} |"
        )
    if not result["passed"]:
        lines.append("")
        lines.append("**Next:** tune weights, re-run shadow validation, document attempt below.")
    return "\n".join(lines)


def _pct(value):
    if value is None:
        return "—"
    try:
        return f"{float(value) * 100:+.2f}%"
    except (TypeError, ValueError):
        return "—"
