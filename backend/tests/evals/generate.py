"""Record a real model response for every gold case. THIS CALLS THE PAID API.

    python -m tests.evals.generate

Needs ANTHROPIC_API_KEY. Touches no database: spend is capped in memory.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date

# Set before the app reads its settings, so a local .env cannot point this at a real database.
os.environ["DATABASE_URL"] = ""
os.environ["SUPABASE_URL"] = ""

from portfolio_intel.llm import cost_tracker
from portfolio_intel.llm.client import LLMClient
from portfolio_intel.theses import generate as pipeline

from . import prompts

SPEND_CAP_USD = 2.00


class Recorder:
    """Passes calls through to the real client, keeping each raw response."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.calls: list[dict] = []

    def call(self, **kwargs):
        result = self.llm.call(**kwargs)
        self.calls.append(result)
        return result


def main() -> int:
    spent: list[float] = []

    def within_cap() -> None:
        if sum(spent) >= SPEND_CAP_USD:
            raise SystemExit(f"Stopped: spend cap of ${SPEND_CAP_USD:.2f} reached")

    cost_tracker.assert_within_budget = within_cap
    cost_tracker.log_cost = lambda **kw: spent.append(kw["cost_usd"])

    cases = {}
    llm = LLMClient()
    for case in prompts.load_gold_set():
        recorder = Recorder(llm)
        try:
            pipeline._call_with_retry(recorder, **prompts.build_prompt(case))
        except RuntimeError as exc:
            # Record the bad output anyway: the runner should report it, not hide it.
            print(f"{case['id']}: {exc}")
        cases[case["id"]] = {
            "model": recorder.calls[-1]["model"],
            "attempts": len(recorder.calls),
            "response": recorder.calls[-1]["text"],
        }
        print(f"{case['id']}: recorded ({len(recorder.calls)} attempt(s), total ${sum(spent):.3f})")

    prompts.FIXTURES_PATH.write_text(
        json.dumps(
            {"prompt_hash": prompts.prompt_hash(), "recorded_on": date.today().isoformat(), "cases": cases},
            indent=2,
        )
        + "\n"
    )
    print(f"Estimated spend: ${sum(spent):.3f}. Now run: python -m tests.evals.runner")
    return 0


if __name__ == "__main__":
    sys.exit(main())
