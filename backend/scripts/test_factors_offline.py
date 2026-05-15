"""Sanity-check momentum and technical factor compute against DB-backed price history.

Reads prices_daily for one or more tickers, runs the price-only factor groups,
prints the resulting sub-factor values. Does not touch yfinance.

Usage:
    python scripts/test_factors_offline.py AAPL MSFT GOOG
"""

from __future__ import annotations

import sys

import pandas as pd

from portfolio_intel.db.client import get_db
from portfolio_intel.factors import momentum, technical


def load_history(ticker: str) -> pd.DataFrame:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT date, open, high, low, close, adj_close, volume "
            "FROM prices_daily WHERE ticker = %s ORDER BY date",
            (ticker,),
        )
        rows = cur.fetchall()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df = df.set_index("date")
    for col in ("open", "high", "low", "close", "adj_close"):
        df[col] = df[col].astype(float)
    return df


def main() -> None:
    tickers = sys.argv[1:] or ["AAPL"]
    for t in tickers:
        df = load_history(t)
        if df.empty:
            print(f"{t}: no price history in DB")
            continue
        print(f"\n{t}: {len(df)} rows  {df.index.min()} → {df.index.max()}")
        mom = momentum.compute(df)
        tech = technical.compute(df)
        for k, v in {**mom, **tech}.items():
            print(f"  {k:24s} {v if v is None else round(v, 4)}")


if __name__ == "__main__":
    main()
