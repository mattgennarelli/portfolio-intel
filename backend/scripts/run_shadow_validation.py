"""Run shadow-mode backfill + validation, write report to FAILURES.md if failed."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from portfolio_intel.db.repositories import factor_scores as score_repo
from portfolio_intel.shadow.backfill import backfill_history
from portfolio_intel.shadow.report import render_markdown
from portfolio_intel.shadow.validate import validate_runs

REPO_ROOT = Path(__file__).resolve().parents[2]
FAILURES_PATH = REPO_ROOT / "FAILURES.md"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", default="2024-01-01", help="ISO date for backfill start")
    parser.add_argument("--no-backfill", action="store_true", help="Skip backfill, only validate existing rows")
    args = parser.parse_args()

    version = score_repo.get_active_weight_version()

    if not args.no_backfill:
        n = backfill_history(since=date.fromisoformat(args.since))
        print(f"Backfilled {n} shadow rows for {version['version_name']}")

    result = validate_runs(factor_model_version=version["version_name"])
    md = render_markdown(result)
    print()
    print(md)

    if not result["passed"]:
        with FAILURES_PATH.open("a") as f:
            f.write("\n\n")
            f.write(md)
            f.write("\n")
        print(f"\nValidation FAILED — appended to {FAILURES_PATH}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
