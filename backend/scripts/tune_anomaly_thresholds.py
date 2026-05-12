"""Produce a precision/recall report for anomaly thresholds vs subsequent material events.

Reads anomaly_scans + events tables, computes whether each anomaly was followed within 5 days
by an event of materiality > 0.5 on the same ticker.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from portfolio_intel.db.client import get_db


def report() -> None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.ticker, a.scan_at, a.signals,
                       EXISTS (
                         SELECT 1 FROM events e
                         WHERE e.ticker = a.ticker
                           AND e.occurred_at BETWEEN a.scan_at AND a.scan_at + interval '5 days'
                           AND e.materiality_score > 0.5
                       ) AS confirmed
                FROM anomaly_scans a
                WHERE a.scan_at >= now() - interval '60 days'
                """
            )
            rows = cur.fetchall()

    if not rows:
        print("No anomalies in last 60 days.")
        return
    confirmed = sum(1 for r in rows if r["confirmed"])
    total = len(rows)
    precision = confirmed / total if total else 0
    print(f"Anomalies in last 60d: {total}")
    print(f"Confirmed by subsequent material event: {confirmed} ({precision:.1%})")


if __name__ == "__main__":
    report()
