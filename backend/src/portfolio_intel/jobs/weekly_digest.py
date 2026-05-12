"""Weekly digest: portfolio-level Opus narrative delivered Saturday morning."""

from __future__ import annotations

import logging
from datetime import date
from uuid import UUID

from ..alerts.telegram import send_message
from ..config import get_settings
from ..db.repositories import positions as position_repo
from ..llm.client import LLMClient
from ..theses.context import build as build_context
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        log.error("APP_USER_ID not set — cannot run weekly_digest")
        return

    user_id = UUID(s.app_user_id)
    with job_run("weekly_digest") as state:
        positions = position_repo.list_for_user(user_id)
        if not positions:
            log.info("no positions; weekly digest skipped")
            return

        if dry_run():
            log.info("dry-run: would generate weekly digest")
            return

        ctx = build_context(
            user_id=user_id,
            account_id=UUID(positions[0]["account_id"]),
            ticker=positions[0]["ticker"],
            purpose="weekly_digest",
        )
        llm = LLMClient()
        result = llm.call(
            purpose="weekly_digest",
            system_prompt=(
                "You are a senior portfolio manager writing a weekly digest for a single user. "
                "Synthesize across all holdings; do not output a single-ticker thesis."
            ),
            cached_static_context=ctx["cached_static"],
            dynamic_context=ctx["dynamic"],
            instruction="Write a portfolio-level weekly digest in markdown. Under 1500 words.",
            metadata={"week_of": date.today().isoformat()},
        )
        send_message("📰 Weekly digest:\n\n" + result["text"][:3500])
        state["records_processed"] = 1
        state["metadata"]["cost_usd"] = result["cost_usd"]


if __name__ == "__main__":
    main()
