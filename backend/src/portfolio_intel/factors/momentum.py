"""Momentum sub-factors from price history.

12-1 month momentum follows Jegadeesh-Titman: total return over the last 12 months
EXCLUDING the most recent month (to avoid short-term reversal).
"""

from __future__ import annotations

import pandas as pd


def compute(history: pd.DataFrame | None) -> dict[str, float | None]:
    if history is None or history.empty:
        return {"return_12_1": None, "price_vs_200ma": None, "return_6m": None}
    closes = _close_series(history)
    if closes is None or closes.empty:
        return {"return_12_1": None, "price_vs_200ma": None, "return_6m": None}
    return {
        "return_12_1": _return_12_1(closes),
        "price_vs_200ma": _price_vs_200ma(closes),
        "return_6m": _trailing_return(closes, 126),
    }


def _close_series(history: pd.DataFrame) -> pd.Series | None:
    if "adj_close" in history.columns:
        return history["adj_close"].dropna()
    if "close" in history.columns:
        return history["close"].dropna()
    return None


def _return_12_1(closes: pd.Series) -> float | None:
    """Trailing 12-month return EXCLUDING the most recent ~21 trading days."""
    if len(closes) < 252:
        return None
    end_idx = -22
    start_idx = -252 - 22 if len(closes) >= 274 else 0
    if abs(start_idx) > len(closes):
        return None
    end_p = closes.iloc[end_idx]
    start_p = closes.iloc[start_idx]
    if start_p <= 0:
        return None
    return float(end_p / start_p - 1.0)


def _price_vs_200ma(closes: pd.Series) -> float | None:
    if len(closes) < 200:
        return None
    ma = closes.rolling(200).mean().iloc[-1]
    if ma is None or ma == 0:
        return None
    return float(closes.iloc[-1] / ma - 1.0)


def _trailing_return(closes: pd.Series, days: int) -> float | None:
    if len(closes) < days + 1:
        return None
    return float(closes.iloc[-1] / closes.iloc[-days - 1] - 1.0)
