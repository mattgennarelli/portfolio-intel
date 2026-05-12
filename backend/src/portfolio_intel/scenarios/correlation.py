"""Cross-holding return correlation matrix (Phase 2 — minimal v0 stub)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd

from ..data.yfinance_client import YFinanceClient


def correlation_matrix(tickers: list[str], *, lookback_days: int = 252) -> dict[str, Any]:
    if not tickers:
        return {"tickers": [], "matrix": []}
    yf = YFinanceClient()
    since = date.today() - timedelta(days=lookback_days + 30)
    histories = yf.batch_history(tickers, since=since)
    series = {}
    for t, df in histories.items():
        if df is None or df.empty or "close" not in df.columns:
            continue
        series[t] = df["close"].pct_change().dropna()
    if not series:
        return {"tickers": [], "matrix": []}
    df = pd.DataFrame(series).dropna(how="all").fillna(0)
    corr = df.corr()
    return {
        "tickers": list(corr.columns),
        "matrix": corr.round(3).values.tolist(),
    }
