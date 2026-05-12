"""Standalone job: recompute factor scores for the universe (or a subset).

Useful as a standalone step before shadow validation or after weight updates.
"""

from __future__ import annotations

import logging

from ..db.repositories import tickers as ticker_repo
from ..factors.score import score_universe
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    with job_run("factor_scores_recompute") as state:
        universe = ticker_repo.list_universe()
        tickers = [row["ticker"] for row in universe]
        if dry_run():
            log.info("dry-run: would recompute factor scores for %d tickers", len(tickers))
            return
        scored = score_universe(tickers)
        state["records_processed"] = len(scored)


if __name__ == "__main__":
    main()
