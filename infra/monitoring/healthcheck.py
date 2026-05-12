"""Lightweight healthcheck — run from an external uptime monitor (Better Uptime, etc.)."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta

import psycopg


def main() -> int:
    import os
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("DATABASE_URL not set"); return 2

    with psycopg.connect(db_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT MAX(completed_at) FROM job_runs WHERE job_name = 'nightly_tier1'")
        row = cur.fetchone()
        last = row[0] if row else None
        if last is None or last < datetime.utcnow() - timedelta(hours=36):
            print("nightly_tier1 has not completed in 36h"); return 1

        cur.execute("SELECT MAX(scan_at) FROM anomaly_scans")
        row = cur.fetchone()
        last_scan = row[0] if row else None
        if last_scan is None or last_scan < datetime.utcnow() - timedelta(hours=8):
            print("universe scan stale"); return 1

    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
