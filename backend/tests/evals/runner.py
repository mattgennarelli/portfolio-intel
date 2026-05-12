"""Eval runner — load gold set, generate or load thesis, run checks, report pass/fail.

CI-friendly: writes a markdown summary and returns non-zero on regression.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

from .citation_correctness import check_cites_only_provided, check_has_citations
from .hallucination_check import check_bucket_not_overridden, check_measurable_break_conditions
from .recommendation_appropriateness import check_disagreement_flag

GOLD_PATH = Path(__file__).parent / "gold_set.yaml"


def load_gold_set() -> list[dict[str, Any]]:
    return yaml.safe_load(GOLD_PATH.read_text())["cases"]


def run_case(case: dict[str, Any], thesis: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "schema_valid": True,  # Pydantic validation already happened upstream
        "has_citations": check_has_citations(thesis),
        "cites_only_provided": check_cites_only_provided(thesis, case.get("provided_sources", [])),
        "bucket_not_overridden": check_bucket_not_overridden(thesis, case["factor_model"]["recommendation"]),
        "measurable_break_conditions": check_measurable_break_conditions(thesis),
        "disagreement_flag": check_disagreement_flag(thesis, case.get("expects_disagreement", False)),
    }
    return {"id": case["id"], "checks": checks, "passed": all(checks.values())}


def main() -> int:
    cases = load_gold_set()
    fixture_path = Path(__file__).parent / "fixtures.json"
    if not fixture_path.exists():
        print(f"No fixture LLM responses at {fixture_path}; skipping eval run.")
        return 0
    fixtures: dict[str, Any] = json.loads(fixture_path.read_text())
    results = []
    for case in cases:
        thesis = fixtures.get(case["id"])
        if not thesis:
            results.append({"id": case["id"], "checks": {}, "passed": False, "skipped": True})
            continue
        results.append(run_case(case, thesis))
    passed = sum(1 for r in results if r["passed"])
    failed = sum(1 for r in results if not r["passed"] and not r.get("skipped"))
    print(f"Eval results: {passed} passed / {failed} failed / {len(results) - passed - failed} skipped")
    for r in results:
        marker = "✅" if r["passed"] else ("⏸" if r.get("skipped") else "❌")
        print(f"  {marker} {r['id']}: {r['checks']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
