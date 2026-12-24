"""Check recorded model responses for every gold case. No network, no API key.

Exits non-zero if fixtures are missing, stale or incomplete, or any check fails.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from pydantic import ValidationError

from portfolio_intel.theses.generate import _extract_json
from portfolio_intel.theses.schema import Thesis
from portfolio_intel.theses.weight_check import weight_errors

from . import prompts
from .citation_correctness import check_cites_only_provided, check_has_citations
from .hallucination_check import check_bucket_not_overridden, check_measurable_break_conditions
from .recommendation_appropriateness import check_disagreement_flag, check_disagreement_names_bucket

REGENERATE = "Regenerate with: python -m tests.evals.generate (calls the paid API)"


def run_case(case: dict[str, Any], response: str) -> dict[str, Any]:
    try:
        thesis = Thesis.model_validate(_extract_json(response)).model_dump()
    except (json.JSONDecodeError, ValidationError) as exc:
        return {"id": case["id"], "checks": {"schema_valid": False}, "passed": False, "error": str(exc)}
    checks = {
        "schema_valid": True,
        "has_citations": check_has_citations(thesis),
        "cites_only_provided": check_cites_only_provided(thesis, prompts.provided_sources(case)),
        "bucket_not_overridden": check_bucket_not_overridden(thesis, case["factor_scores"]["recommendation"]),
        "measurable_break_conditions": check_measurable_break_conditions(thesis),
        "disagreement_flag": check_disagreement_flag(thesis, case["expects_disagreement"]),
        "disagreement_names_bucket": check_disagreement_names_bucket(thesis, case["factor_scores"]["recommendation"]),
        "weights_match_input": not weight_errors(
            thesis,
            current=case["position"].get("current_weight_pct"),
            target=case["position"].get("target_weight_pct"),
        ),
    }
    return {"id": case["id"], "checks": checks, "passed": all(checks.values())}


def main() -> int:
    if not prompts.FIXTURES_PATH.exists():
        print(f"FAIL: no recorded responses at {prompts.FIXTURES_PATH.name}.\n{REGENERATE}")
        return 1
    fixtures = json.loads(prompts.FIXTURES_PATH.read_text())
    if fixtures.get("prompt_hash") != prompts.prompt_hash():
        print(f"FAIL: the prompt, schema or gold set changed since the responses were recorded.\n{REGENERATE}")
        return 1

    results = []
    for case in prompts.load_gold_set():
        recorded = fixtures["cases"].get(case["id"])
        if not recorded:
            results.append({"id": case["id"], "checks": {}, "passed": False, "error": "no recorded response"})
            continue
        results.append(run_case(case, recorded["response"]))

    failed = [r for r in results if not r["passed"]]
    print(f"Eval results: {len(results) - len(failed)} passed / {len(failed)} failed")
    for r in results:
        bad = [name for name, ok in r["checks"].items() if not ok]
        detail = "" if r["passed"] else f": {', '.join(bad) or r['error']}"
        print(f"  {'PASS' if r['passed'] else 'FAIL'} {r['id']}{detail}")
    return 1 if failed or not results else 0


if __name__ == "__main__":
    sys.exit(main())
