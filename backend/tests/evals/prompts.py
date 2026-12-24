"""Turn a gold case into the prompt the app would send, and fingerprint what shapes it."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml

from portfolio_intel.theses import context, generate, schema

EVALS_DIR = Path(__file__).parent
GOLD_PATH = EVALS_DIR / "gold_set.yaml"
FIXTURES_PATH = EVALS_DIR / "fixtures.json"

# A change to any of these can change what the model is asked or what counts as
# valid, so recorded responses are stale until they are generated again.
HASHED_FILES = [
    generate.PROMPTS_DIR / "system_prompt.md",
    generate.PROMPTS_DIR / "tier1_deep.md",
    generate.PROMPTS_DIR / "event_triggered.md",
    Path(schema.__file__),
    Path(context.__file__),
    GOLD_PATH,
]


def load_gold_set() -> list[dict[str, Any]]:
    return yaml.safe_load(GOLD_PATH.read_text())["cases"]


def prompt_hash() -> str:
    digest = hashlib.sha256()
    for path in HASHED_FILES:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def provided_sources(case: dict[str, Any]) -> list[str]:
    return [item["url"] for item in case["filings"] + case["news"]]


def build_prompt(case: dict[str, Any]) -> dict[str, str]:
    """The keyword arguments `generate._call_with_retry` takes for this case."""
    identity = case["identity"] | {"ticker": case["ticker"]}
    score = dict(case["factor_scores"])
    purpose = case["purpose"]
    instruction = context._instruction_block(purpose, case.get("trigger_reason"), has_prior=False)
    return {
        "purpose": purpose,
        "ticker": case["ticker"],
        "system_prompt": (generate.PROMPTS_DIR / "system_prompt.md").read_text(),
        "cached_static": context._format_static(identity, case["ticker"], case["filings"], case["news"]),
        "dynamic": context._dynamic_block(score, [], case.get("position"), None, {}, {}),
        "instruction": instruction + "\n\n" + generate.load_template(purpose),
    }
