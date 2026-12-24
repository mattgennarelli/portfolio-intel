"""The eval runner must fail loudly: missing, stale, partial and invalid fixtures."""

import json

import pytest

from tests.evals import prompts, runner

GOOD = {
    "headline": "A thesis headline that is comfortably long enough to pass the word count",
    "bull_case": "The business keeps compounding revenue with high returns on capital.",
    "bear_case": "Valuation already assumes growth that could easily fail to arrive.",
    "narrative": "Factor scores are mixed and nothing material changed. " * 5,
    "thesis_break_conditions": ["Revenue growth falls below 5% for two quarters"],
    "citations": [],
}


def _response(case, **overrides):
    citation = {"type": "sec_filing", "url": prompts.provided_sources(case)[0]}
    thesis = GOOD | {"citations": [citation], "llm_disagreement": None} | overrides
    if case["expects_disagreement"] and "llm_disagreement" not in overrides:
        thesis["llm_disagreement"] = "HOLD, not AVOID: the factors miss the permit."
    return json.dumps(thesis)


@pytest.fixture
def record(tmp_path, monkeypatch):
    def write(cases=None, prompt_hash=None, known=None):
        path = tmp_path / "fixtures.json"
        if cases is None:
            cases = {c["id"]: {"response": _response(c)} for c in prompts.load_gold_set()}
        path.write_text(json.dumps({"prompt_hash": prompt_hash or prompts.prompt_hash(), "cases": cases}))
        monkeypatch.setattr(prompts, "FIXTURES_PATH", path)
        known_path = tmp_path / "known_failures.yaml"
        known_path.write_text(json.dumps(known or {}))
        monkeypatch.setattr(runner, "KNOWN_FAILURES_PATH", known_path)

    return write


def test_passes_when_every_case_is_recorded_and_clean(record):
    record()
    assert runner.main() == 0


def test_missing_fixtures_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(prompts, "FIXTURES_PATH", tmp_path / "absent.json")
    assert runner.main() == 1


def test_changed_prompt_fails(record):
    record(prompt_hash="0" * 64)
    assert runner.main() == 1


def test_one_missing_case_fails(record):
    cases = prompts.load_gold_set()[1:]
    record(cases={c["id"]: {"response": _response(c)} for c in cases})
    assert runner.main() == 1


def _failing_first_case():
    """Fixtures where only the first case fails, on citing an invented source."""
    cases = {c["id"]: {"response": _response(c)} for c in prompts.load_gold_set()}
    first = prompts.load_gold_set()[0]
    invented = [{"type": "news", "url": "https://example.com/made-up"}]
    cases[first["id"]] = {"response": _response(first, citations=invented)}
    return first["id"], cases


def test_listed_failure_is_tolerated(record):
    case_id, cases = _failing_first_case()
    record(cases=cases, known={case_id: {"checks": ["cites_only_provided"]}})
    assert runner.main() == 0


def test_listed_case_failing_a_different_check_fails(record):
    case_id, cases = _failing_first_case()
    record(cases=cases, known={case_id: {"checks": ["measurable_break_conditions"]}})
    assert runner.main() == 1


def test_unlisted_failure_fails(record):
    _, cases = _failing_first_case()
    record(cases=cases)
    assert runner.main() == 1


def test_listed_case_that_now_passes_fails(record):
    record(known={prompts.load_gold_set()[0]["id"]: {"checks": ["cites_only_provided"]}})
    assert runner.main() == 1


def test_schema_is_really_validated():
    case = prompts.load_gold_set()[0]
    result = runner.run_case(case, _response(case, headline="too short"))
    assert result["checks"] == {"schema_valid": False}


def test_invented_source_fails():
    case = prompts.load_gold_set()[0]
    invented = [{"type": "news", "url": "https://example.com/made-up"}]
    assert not runner.run_case(case, _response(case, citations=invented))["checks"]["cites_only_provided"]


def test_every_case_builds_a_prompt_containing_its_sources():
    for case in prompts.load_gold_set():
        built = prompts.build_prompt(case)
        assert all(url in built["cached_static"] for url in prompts.provided_sources(case))
