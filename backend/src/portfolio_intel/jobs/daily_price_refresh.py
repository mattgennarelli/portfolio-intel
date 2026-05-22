"""Daily refresh: fetch recent EOD prices for every ticker we already track.

Distinct from ``scripts_entry.backfill_prices`` which only handles *new*
tickers — this job updates the *latest dates* for everything in
``prices_daily``. Designed to run on cron before ``factor_scores_recompute``
and ``nightly_tier1`` so downstream layers see today's close.

Idempotent: ``INSERT … ON CONFLICT (ticker, date) DO NOTHING`` means re-runs
are safe.
"""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import pandas as pd

from ..data.yfinance_client import YFinanceClient
from ..db.client import get_db
from ._common import dry_run, job_run


log = logging.getLogger(__name__)

# Calendar days of overlap with what's already in the DB. 14 is generous —
# covers a weekend + a long holiday break and gives us idempotence.
LOOKBACK_DAYS = 14
BATCH_SIZE = 20
INTER_BATCH_SLEEP_SECS = 1.5


def _f(v):
    if v is None:
        return None
    try:
        f = float(v)
        if pd.isna(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def main() -> None:
    with job_run("daily_price_refresh") as state:
        with get_db() as conn, conn.cursor() as cur:
            cur.execute("SELECT DISTINCT ticker FROM prices_daily ORDER BY ticker")
            tickers = [r["ticker"] for r in cur.fetchall()]
        log.info("daily_price_refresh: %d tickers, dry_run=%s", len(tickers), dry_run())
        if dry_run() or not tickers:
            state["records_processed"] = 0
            return

        yf = YFinanceClient()
        since = date.today() - timedelta(days=LOOKBACK_DAYS)
        inserted_total = 0

        for start in range(0, len(tickers), BATCH_SIZE):
            batch = tickers[start : start + BATCH_SIZE]
            try:
                histories = yf.batch_history(batch, since=since)
            except Exception as exc:  # noqa: BLE001
                state["errors"].append(f"batch {start}-{start+len(batch)}: {exc}")
                log.warning("batch fetch failed: %s", exc)
                continue

            with get_db() as conn, conn.cursor() as cur:
                for ticker, df in histories.items():
                    if df is None or df.empty:
                        continue
                    for d, row in df.iterrows():
                        close = _f(row.get("close"))
                        if close is None:
                            continue
                        vol = row.get("volume")
                        cur.execute(
                            """
                            INSERT INTO prices_daily (ticker, date, open, high, low, close, adj_close, volume)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (ticker, date) DO NOTHING
                            """,
                            (
                                ticker,
                                d,
                                _f(row.get("open")),
                                _f(row.get("high")),
                                _f(row.get("low")),
                                close,
                                _f(row.get("adj_close")),
                                0 if vol is None or pd.isna(vol) else int(vol),
                            ),
                        )
                        if cur.rowcount > 0:
                            inserted_total += 1
            time.sleep(INTER_BATCH_SLEEP_SECS)

        state["records_processed"] = inserted_total
        log.info("daily_price_refresh: inserted %d new rows", inserted_total)


if __name__ == "__main__":
    main()
