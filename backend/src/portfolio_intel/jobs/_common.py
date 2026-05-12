"""Shared scaffolding: job_runs row open/close, error capture, dry-run flag."""

from __future__ import annotations

import logging
import sys
import traceback
from contextlib import contextmanager
from typing import Iterator

from psycopg.types.json import Json

from ..db.client import get_db
from ..observability import configure_logging

log = logging.getLogger(__name__)


@contextmanager
def job_run(name: str) -> Iterator[dict]:
    configure_logging()
    state = {"errors": [], "records_processed": 0, "metadata": {}}
    job_id: str | None = None
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO job_runs (job_name) VALUES (%s) RETURNING id
                    """,
                    (name,),
                )
                row = cur.fetchone()
                job_id = str(row["id"]) if row else None
        log.info("job %s started (id=%s)", name, job_id)
        yield state
        status = "success" if not state["errors"] else "partial"
    except Exception as exc:  # noqa: BLE001
        log.error("job %s failed: %s", name, exc)
        state["errors"].append(traceback.format_exc())
        status = "failed"
    finally:
        if job_id:
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE job_runs
                    SET completed_at = now(),
                        status = %s,
                        records_processed = %s,
                        errors_count = %s,
                        error_messages = %s,
                        metadata = %s
                    WHERE id = %s
                    """,
                    (
                        status,
                        state["records_processed"],
                        len(state["errors"]),
                        Json(state["errors"]) if state["errors"] else None,
                        Json(state["metadata"]) if state["metadata"] else None,
                        job_id,
                    ),
                )
        log.info("job %s finished status=%s records=%d errors=%d", name, status, state["records_processed"], len(state["errors"]))


def dry_run() -> bool:
    return "--dry-run" in sys.argv
