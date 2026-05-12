"""Technical sub-factors: RSI(14), distance from 52-week extremes, Bollinger position."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute(history: pd.DataFrame | None) -> dict[str, float | None]:
    if history is None or history.empty:
        return {
            "rsi_14": None,
            "distance_52w_high": None,
            "distance_52w_low": None,
            "bollinger_position": None,
        }
    closes = _close_series(history)
    if closes is None or closes.empty:
        return {
            "rsi_14": None,
            "distance_52w_high": None,
            "distance_52w_low": None,
            "bollinger_position": None,
        }
    return {
        "rsi_14": _rsi(closes, 14),
        "distance_52w_high": _distance_from_extreme(closes, "high"),
        "distance_52w_low": _distance_from_extreme(closes, "low"),
        "bollinger_position": _bollinger_position(closes),
    }


def _close_series(history: pd.DataFrame) -> pd.Series | None:
    if "adj_close" in history.columns:
        return history["adj_close"].dropna()
    if "close" in history.columns:
        return history["close"].dropna()
    return None


def _rsi(closes: pd.Series, period: int) -> float | None:
    if len(closes) < period + 1:
        return None
    delta = closes.diff().dropna()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = -delta.clip(upper=0).rolling(period).mean()
    if loss.iloc[-1] == 0:
        return 100.0
    rs = gain.iloc[-1] / loss.iloc[-1]
    return float(100.0 - 100.0 / (1.0 + rs))


def _distance_from_extreme(closes: pd.Series, kind: str) -> float | None:
    window = closes.tail(252)
    if window.empty:
        return None
    extreme = window.max() if kind == "high" else window.min()
    if extreme == 0:
        return None
    last = window.iloc[-1]
    if kind == "high":
        return float(last / extreme - 1.0)  # negative when below high
    return float(last / extreme - 1.0)  # positive when above low


def _bollinger_position(closes: pd.Series, period: int = 20, mult: float = 2.0) -> float | None:
    if len(closes) < period:
        return None
    ma = closes.rolling(period).mean().iloc[-1]
    std = closes.rolling(period).std(ddof=0).iloc[-1]
    if std == 0 or np.isnan(std):
        return None
    upper = ma + mult * std
    lower = ma - mult * std
    last = closes.iloc[-1]
    if upper == lower:
        return 0.0
    return float((last - lower) / (upper - lower))
