"""Tier 3 universe scan: 4-hourly during US market hours."""

from __future__ import annotations

import logging
from uuid import UUID

from ..anomaly.scan import scan_universe
from ..anomaly.promote import prune_expired_watchlist
from ..config import get_settings
from ..db.repositories import positions as position_repo
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        log.error("APP_USER_ID not set — cannot run universe_scan")
        return
    user_id = UUID(s.app_user_id)

    positions = position_repo.list_for_user(user_id)
    account_id = UUID(positions[0]["account_id"]) if positions else None

    with job_run("universe_scan") as state:
        if dry_run():
            log.info("dry-run: would scan universe")
            return
        results = scan_universe(user_id=user_id, account_id=account_id, limit=None)
        state["records_processed"] = len(results)
        state["metadata"]["promotions"] = sum(1 for r in results if r.get("promoted"))
        try:
            pruned = prune_expired_watchlist()
            state["metadata"]["watchlist_pruned"] = pruned
        except Exception as exc:  # noqa: BLE001
            state["errors"].append(f"prune watchlist: {exc}")


if __name__ == "__main__":
    main()
