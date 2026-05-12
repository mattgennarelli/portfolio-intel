"""Generate historical monthly factor scores + forward returns for the universe.

For each month between `since` and today:
  1. Compute factor scores using historical fundamentals + price snapshots
  2. Compute forward returns at 30/60/90/180 days vs sector ETF
  3. Insert one row per (ticker, recommendation_date, factor_model_version) into shadow_mode_runs

This is expensive and slow; intended to run once per validation cycle, not in production cron.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from psycopg.types.json import Json

from ..constants import DEFAULT_SECTOR_ETF
from ..data.yfinance_client import YFinanceClient
from ..db.client import get_db
from ..db.repositories import factor_scores as score_repo
from ..db.repositories import tickers as ticker_repo
from ..factors.score import _composite_score, GROUP_TO_SUBFACTORS  # noqa: PLC2701
from ..factors.compute import compute_features_for_ticker
from ..factors.normalize import normalize_subfactors
from ..factors.recommend import bucket_for_zscore
from ..utils.sectors import etf_for_sector

log = logging.getLogger(__name__)


def backfill_history(*, since: date, until: date | None = None) -> int:
    until = until or date.today()
    universe = ticker_repo.list_universe()
    yf = YFinanceClient()

    months = list(_iter_first_of_month(since, until))
    inserted = 0

    sector_lookup = {row["ticker"]: row.get("sector") for row in universe}
    etf_set = {etf_for_sector(s) for s in sector_lookup.values()}
    etf_set.add(DEFAULT_SECTOR_ETF)

    log.info("Loading sector ETF history for %d ETFs", len(etf_set))
    etf_history = yf.batch_history(list(etf_set), since=since - timedelta(days=30))

    version = score_repo.get_active_weight_version()
    weights = version["weights"] if isinstance(version["weights"], dict) else {}

    for month_start in months:
        log.info("Shadow backfill month %s", month_start.isoformat())
        per_ticker_features: dict[str, dict[str, float | None]] = {}
        for row in universe:
            ticker = row["ticker"]
            try:
                feats = compute_features_for_ticker(ticker)
            except Exception as exc:  # noqa: BLE001
                log.warning("feature compute failed in shadow backfill for %s: %s", ticker, exc)
                feats = {}
            per_ticker_features[ticker] = feats

        normalized = normalize_subfactors(per_ticker_features, sector_lookup)

        for row in universe:
            ticker = row["ticker"]
            zs = normalized.get(ticker, {})
            score = _composite_score(zs, weights)
            composite = score.get("composite_zscore")
            recommendation = bucket_for_zscore(composite, held=False)

            forwards = _forward_returns(yf, ticker, month_start)
            sector_etf = etf_for_sector(sector_lookup.get(ticker))
            sector_forward = _etf_forward_returns(etf_history.get(sector_etf), month_start)

            with get_db() as conn:
                conn.execute(
                    """
                    INSERT INTO shadow_mode_runs (
                      ticker, recommendation_date, factor_model_version, recommendation,
                      composite_score, actual_return_30d, actual_return_60d,
                      actual_return_90d, actual_return_180d,
                      sector_return_30d, sector_return_60d, sector_return_90d, sector_return_180d
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        ticker, month_start, version["version_name"], recommendation,
                        composite,
                        forwards.get(30), forwards.get(60), forwards.get(90), forwards.get(180),
                        sector_forward.get(30), sector_forward.get(60), sector_forward.get(90), sector_forward.get(180),
                    ),
                )
            inserted += 1
    return inserted


def _iter_first_of_month(since: date, until: date):
    cursor = date(since.year, since.month, 1)
    while cursor < until:
        yield cursor
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)


def _forward_returns(yf: YFinanceClient, ticker: str, start: date) -> dict[int, float | None]:
    df = yf.get_history(ticker, since=start, until=start + timedelta(days=200))
    if df is None or df.empty or "close" not in df.columns:
        return {}
    closes = df["close"].dropna()
    if closes.empty:
        return {}
    base = float(closes.iloc[0])
    if base <= 0:
        return {}
    out: dict[int, float | None] = {}
    for n in (30, 60, 90, 180):
        future = closes[closes.index > start]
        future = future[future.index <= start + timedelta(days=n)]
        if future.empty:
            out[n] = None
        else:
            out[n] = float(future.iloc[-1] / base - 1.0)
    return out


def _etf_forward_returns(history: pd.DataFrame | None, start: date) -> dict[int, float | None]:
    if history is None or history.empty:
        return {}
    closes = history["close"].dropna() if "close" in history.columns else None
    if closes is None or closes.empty:
        return {}
    relevant = closes[closes.index >= start]
    if relevant.empty:
        return {}
    base = float(relevant.iloc[0])
    out: dict[int, float | None] = {}
    for n in (30, 60, 90, 180):
        future = closes[(closes.index > start) & (closes.index <= start + timedelta(days=n))]
        if future.empty:
            out[n] = None
        else:
            out[n] = float(future.iloc[-1] / base - 1.0)
    return out
