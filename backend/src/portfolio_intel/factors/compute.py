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

from ..data.yfinance_client import YFinanceClient
from ..db.repositories import analyst as analyst_repo
from ..db.repositories import fundamentals as fund_repo
from ..db.repositories import prices as price_repo
from ..utils.math import safe_div
from . import growth, momentum, quality, sentiment, technical, value

log = logging.getLogger(__name__)


def compute_features_for_ticker(
    ticker: str,
    *,
    yf: YFinanceClient | None = None,
    history: pd.DataFrame | None = None,
    fundamentals: dict[str, Any] | None = None,
    offline: bool = False,
) -> dict[str, float | None]:
    """Compute all sub-factor features for a single ticker.

    Returns dict keyed by sub-factor name (e.g. 'pe_ttm', 'roe', 'return_12_1').

    `offline=True` skips yfinance fallback for missing fundamentals/history —
    used for wide-universe scoring where 3k tickers × API calls would throttle.
    Missing data yields None sub-factors which are dropped during normalization.
    """
    if fundamentals is None:
        fundamentals = fund_repo.get_latest(ticker)
        if fundamentals is None and not offline:
            log.debug("fundamentals cache miss for %s — falling back to yfinance", ticker)
            fundamentals = (yf or YFinanceClient()).get_fundamentals(ticker)
    fundamentals = fundamentals or {}

    if history is None:
        since = date.today() - timedelta(days=420)
        history = price_repo.get_history(ticker, since=since)
        if (history is None or history.empty) and not offline:
            log.debug("prices_daily cache miss for %s — falling back to yfinance", ticker)
            history = (yf or YFinanceClient()).get_history(ticker, since=since)

    feats: dict[str, float | None] = {}

    feats.update(value.compute(fundamentals))
    feats.update(quality.compute(fundamentals))
    feats.update(growth.compute(fundamentals))
    feats.update(momentum.compute(history))
    feats.update(technical.compute(history))

    today_snap = analyst_repo.get_latest(ticker)
    prior_snap = (
        analyst_repo.get_on_or_before(ticker, date.today() - timedelta(days=90))
        if today_snap else None
    )
    feats.update(sentiment.compute(fundamentals, today_snap, prior_snap))

    return feats
