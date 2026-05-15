"""Repository for `prices_daily` table."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from ..client import get_db


def get_history(ticker: str, *, since: date, until: date | None = None) -> pd.DataFrame:
    """Return EOD OHLCV from prices_daily. Empty DataFrame if no rows.

    Column shape matches YFinanceClient.get_history(): open/high/low/close/adj_close/volume,
    indexed by date, values cast to float.
    """
    sql = (
        "SELECT date, open, high, low, close, adj_close, volume "
        "FROM prices_daily WHERE ticker = %s AND date >= %s"
    )
    params: list[Any] = [ticker, since]
    if until is not None:
        sql += " AND date <= %s"
        params.append(until)
    sql += " ORDER BY date"
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).set_index("date")
    for col in ("open", "high", "low", "close", "adj_close", "volume"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df
