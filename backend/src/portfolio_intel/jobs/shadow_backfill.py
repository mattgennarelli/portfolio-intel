"""Shadow-mode backfill job — wraps shadow.backfill.backfill_history()."""

from __future__ import annotations

import logging
from datetime import date

from ..shadow.backfill import backfill_history
from ..shadow.report import render_markdown
from ..shadow.validate import validate_runs
from ..db.repositories import factor_scores as score_repo
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    with job_run("shadow_backfill") as state:
        if dry_run():
            log.info("dry-run: would backfill from 2024-01-01")
            return
        version = score_repo.get_active_weight_version()
        n = backfill_history(since=date(2024, 1, 1))
        state["records_processed"] = n
        result = validate_runs(factor_model_version=version["version_name"])
        state["metadata"]["validation_passed"] = result["passed"]
        log.info("\n%s", render_markdown(result))


if __name__ == "__main__":
    main()
