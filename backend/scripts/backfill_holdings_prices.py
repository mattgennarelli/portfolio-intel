"""Targeted price backfill for the user's holdings.

Same logic as backfill_prices.py but scoped to APP_USER_ID's positions. Idempotent.
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from uuid import UUID

import pandas as pd

from portfolio_intel.config import get_settings
from portfolio_intel.data.yfinance_client import YFinanceClient
from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import positions as position_repo


def _f(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set in .env")
    user_id = UUID(s.app_user_id)

    positions = position_repo.list_for_user(user_id)
    tickers = sorted({p["ticker"] for p in positions})
    if not tickers:
        raise SystemExit(f"No positions for user {user_id}")

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT ticker, COUNT(date) AS n FROM prices_daily WHERE ticker = ANY(%s) GROUP BY ticker",
            (tickers,),
        )
        coverage = {r["ticker"]: r["n"] for r in cur.fetchall()}
    missing = [t for t in tickers if coverage.get(t, 0) == 0]
    print(f"Holdings: {tickers}")
    print(f"Already have prices: {[t for t in tickers if coverage.get(t, 0) > 0]}")
    print(f"Will backfill: {missing}")
    if not missing:
        return

    yf = YFinanceClient()
    since = date.today() - timedelta(days=730)

    for chunk_start in range(0, len(missing), 5):
        batch = missing[chunk_start : chunk_start + 5]
        print(f"  fetching {batch}...")
        histories = yf.batch_history(batch, since=since)
        for ticker, df in histories.items():
            if df is None or df.empty:
                print(f"    {ticker}: empty")
                continue
            with get_db() as conn, conn.cursor() as cur:
                for d, row in df.iterrows():
                    vol = row.get("volume")
                    cur.execute(
                        """
                        INSERT INTO prices_daily (ticker, date, open, high, low, close, adj_close, volume)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (ticker, date) DO NOTHING
                        """,
                        (
                            ticker, d,
                            _f(row.get("open")), _f(row.get("high")),
                            _f(row.get("low")), _f(row.get("close")),
                            _f(row.get("adj_close")),
                            0 if vol is None or pd.isna(vol) else int(vol),
                        ),
                    )
            print(f"    {ticker}: {len(df)} rows")
        time.sleep(2)


if __name__ == "__main__":
    main()
