"""Per-ticker feature computation.

Pulls the inputs each factor group needs from the data clients and assembles a flat dict
of sub-factor values keyed by name. Higher-level scoring (normalize, weight, bucket) lives
in score.py.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

from ..data.finnhub_client import FinnhubClient
from ..data.yfinance_client import YFinanceClient
from ..utils.math import safe_div
from . import growth, momentum, quality, sentiment, technical, value

log = logging.getLogger(__name__)


def compute_features_for_ticker(
    ticker: str,
    *,
    yf: YFinanceClient | None = None,
    fh: FinnhubClient | None = None,
    history: pd.DataFrame | None = None,
    fundamentals: dict[str, Any] | None = None,
) -> dict[str, float | None]:
    """Compute all sub-factor features for a single ticker.

    Returns dict keyed by sub-factor name (e.g. 'pe_ttm', 'roe', 'return_12_1').
    """
    yf = yf or YFinanceClient()
    fh = fh or FinnhubClient()

    fundamentals = fundamentals or yf.get_fundamentals(ticker)
    if history is None:
        since = date.today() - timedelta(days=420)
        history = yf.get_history(ticker, since=since)

    feats: dict[str, float | None] = {}

    feats.update(value.compute(fundamentals))
    feats.update(quality.compute(fundamentals))
    feats.update(growth.compute(fundamentals))
    feats.update(momentum.compute(history))
    feats.update(technical.compute(history))

    eps_est = fh.get_eps_estimates(ticker, freq="quarterly")
    pt = fh.get_price_target(ticker)
    feats.update(sentiment.compute(fundamentals, eps_est, pt))

    return feats
