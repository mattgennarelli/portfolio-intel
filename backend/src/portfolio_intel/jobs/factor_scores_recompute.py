"""Standalone job: recompute factor scores for the universe (or a subset).

Useful as a standalone step before shadow validation or after weight updates.
"""

from __future__ import annotations

import logging
from uuid import UUID

from ..config import get_settings
from ..db.repositories import positions as position_repo
from ..db.repositories import tickers as ticker_repo
from ..factors.score import score_universe
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    """Recompute factor scores for the full universe.

    Set FACTOR_SCORES_OFFLINE=1 to skip yfinance/Finnhub fallbacks — required
    when scoring thousands of tickers where the external rate limit would
    dominate runtime.
    """
    import os
    offline = os.environ.get("FACTOR_SCORES_OFFLINE", "").strip() not in ("", "0", "false", "False")
    with job_run("factor_scores_recompute") as state:
        universe = ticker_repo.list_universe()
        tickers = [row["ticker"] for row in universe]
        held: set[str] = set()
        s = get_settings()
        if s.app_user_id:
            held = {p["ticker"] for p in position_repo.list_for_user(UUID(s.app_user_id))}
        if dry_run():
            log.info("dry-run: would recompute factor scores for %d tickers (offline=%s)", len(tickers), offline)
            return
        scored = score_universe(tickers, held_tickers=held, offline=offline)
        state["records_processed"] = len(scored)


if __name__ == "__main__":
    main()
