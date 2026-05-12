"""pytest entrypoint for eval runner — exits zero if all gold cases pass."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .runner import load_gold_set, run_case


@pytest.mark.evals
def test_gold_set_passes_when_fixtures_present():
    fixture_path = Path(__file__).parent / "fixtures.json"
    if not fixture_path.exists():
        pytest.skip("No fixture LLM responses — see runner for offline evals.")
    cases = load_gold_set()
    fixtures = json.loads(fixture_path.read_text())
    failures = []
    for case in cases:
        thesis = fixtures.get(case["id"])
        if not thesis:
            continue
        result = run_case(case, thesis)
        if not result["passed"]:
            failures.append(result)
    assert not failures, f"Eval failures: {failures}"
