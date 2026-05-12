"""Weekly universe membership refresh — picks up new IPOs and removes delistings."""

from __future__ import annotations

import logging

from ..data.universe import UniverseClient
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    with job_run("refresh_universe") as state:
        if dry_run():
            log.info("dry-run: would refresh SEC ticker universe")
            return
        client = UniverseClient()
        n = client.seed_universe(max_tickers=3000, enrich_top_n=0)
        state["records_processed"] = n


if __name__ == "__main__":
    main()
