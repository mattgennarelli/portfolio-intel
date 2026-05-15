"""Backfill fundamentals snapshot for the user's holdings only.

Reads positions for APP_USER_ID, snapshots latest fundamentals via yfinance,
UPSERTs into the fundamentals table. ~10s for 8 holdings.
"""

from __future__ import annotations

import json
import time
from datetime import date
from uuid import UUID

from portfolio_intel.config import get_settings
from portfolio_intel.data.yfinance_client import YFinanceClient
from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import positions as position_repo


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set in .env")
    user_id = UUID(s.app_user_id)

    positions = position_repo.list_for_user(user_id)
    tickers = sorted({p["ticker"] for p in positions})
    if not tickers:
        raise SystemExit(f"No positions for user {user_id}")
    print(f"Fundamentals for {len(tickers)} holdings: {tickers}")

    yf = YFinanceClient()
    fiscal_year = date.today().year

    for i, ticker in enumerate(tickers, 1):
        try:
            data = yf.get_fundamentals(ticker)
        except Exception as exc:
            print(f"  [{i}/{len(tickers)}] {ticker}: FAIL {exc!r}")
            time.sleep(1)
            continue
        if not any(v is not None for k, v in data.items() if k != "fetched_at"):
            print(f"  [{i}/{len(tickers)}] {ticker}: empty payload, skipping")
            continue
        with get_db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO fundamentals
                  (ticker, fiscal_period, fiscal_year, reported_at, data, source)
                VALUES (%s, 'ttm', %s, now(), %s, 'yfinance')
                ON CONFLICT (ticker, fiscal_period, fiscal_year)
                DO UPDATE SET data = EXCLUDED.data, reported_at = EXCLUDED.reported_at
                """,
                (ticker, fiscal_year, json.dumps(data)),
            )
        print(f"  [{i}/{len(tickers)}] {ticker} ok")
        time.sleep(0.4)


if __name__ == "__main__":
    main()
