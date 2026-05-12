"""Tier 3 universe scanner.

For each ticker:
1. Pull recent prices and news count
2. Compute z-score against the cached rolling baseline
3. Persist anomaly_scans row
4. If signal_count >= PROMOTION_MIN_SIGNAL_COUNT, promote to Tier 2
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg.types.json import Json

from ..constants import PROMOTION_MIN_SIGNAL_COUNT, TIER2_TTL_DAYS
from ..data.finnhub_client import FinnhubClient
from ..data.yfinance_client import YFinanceClient
from ..db.client import get_db
from ..db.repositories import tickers as ticker_repo
from . import baselines, thresholds, zscore as zs

log = logging.getLogger(__name__)


def scan_universe(
    *,
    user_id: UUID | None = None,
    account_id: UUID | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Scan all in-universe tickers; return anomalies with promotion outcomes."""
    yf = YFinanceClient()
    fh = FinnhubClient()
    universe = ticker_repo.list_universe()
    if limit:
        universe = universe[:limit]

    out: list[dict[str, Any]] = []
    end = datetime.utcnow().date()
    start_60 = end - timedelta(days=120)

    histories = yf.batch_history([t["ticker"] for t in universe], since=start_60)

    for row in universe:
        ticker = row["ticker"]
        history = histories.get(ticker)
        if history is None or history.empty:
            continue

        signals: list[dict[str, Any]] = []

        if "close" in history.columns and len(history["close"]) >= 2:
            rets = history["close"].pct_change().dropna()
            if not rets.empty:
                last_ret = float(rets.iloc[-1])
                values_60 = rets.iloc[-60:].tolist()
                baselines.upsert_baseline(ticker, "price_return", 60, values_60)
                bl = baselines.get_baseline(ticker, "price_return", 60)
                if bl:
                    z = zs.zscore(last_ret, *bl)
                    if z is not None and thresholds.is_anomalous("price_return", z):
                        signals.append({
                            "metric": "price_return",
                            "z": z,
                            "value": last_ret,
                            "type": "price_anomaly_up" if z > 0 else "price_anomaly_down",
                        })

        if "volume" in history.columns and len(history["volume"]) >= 2:
            vols = history["volume"].astype(float)
            last_vol = float(vols.iloc[-1])
            window = vols.iloc[-60:].tolist()
            baselines.upsert_baseline(ticker, "volume", 60, window)
            bl = baselines.get_baseline(ticker, "volume", 60)
            if bl:
                z = zs.zscore(last_vol, *bl)
                if z is not None and z > thresholds.threshold_for("volume"):
                    signals.append({"metric": "volume", "z": z, "value": last_vol, "type": "volume_anomaly"})

        try:
            news = fh.get_company_news(ticker, since=end - timedelta(days=1))
            news_count = len(news)
            history_window: list[float] = []
            for d_offset in range(60):
                day = end - timedelta(days=d_offset + 1)
                history_window.append(_news_count_for_day(ticker, day, fh))
            baselines.upsert_baseline(ticker, "news_count_24h", 60, history_window)
            bl = baselines.get_baseline(ticker, "news_count_24h", 60)
            if bl:
                z = zs.zscore(float(news_count), *bl)
                if z is not None and z > thresholds.threshold_for("news_count_24h"):
                    signals.append({"metric": "news_count_24h", "z": z, "value": news_count, "type": "news_spike"})
        except Exception as exc:  # noqa: BLE001
            log.warning("news anomaly check failed for %s: %s", ticker, exc)

        if not signals:
            continue

        promoted = False
        if len({s["type"] for s in signals}) >= PROMOTION_MIN_SIGNAL_COUNT and user_id and account_id:
            promoted = _promote_to_tier_2(
                user_id=user_id,
                account_id=account_id,
                ticker=ticker,
                reason=f"anomaly: {sorted({s['type'] for s in signals})}",
            )

        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO anomaly_scans (ticker, signals, signal_count, promoted_to_tier_2)
                VALUES (%s, %s, %s, %s)
                """,
                (ticker, Json(signals), len(signals), promoted),
            )

        out.append({"ticker": ticker, "signals": signals, "promoted": promoted})

    return out


_news_count_cache: dict[tuple[str, str], int] = {}


def _news_count_for_day(ticker: str, day, fh: FinnhubClient) -> float:
    cache_key = (ticker, day.isoformat())
    if cache_key in _news_count_cache:
        return float(_news_count_cache[cache_key])
    try:
        articles = fh.get_company_news(ticker, since=day)
        count = sum(1 for a in articles if a.get("published_at", "").startswith(day.isoformat()))
    except Exception:
        count = 0
    _news_count_cache[cache_key] = count
    return float(count)


def _promote_to_tier_2(*, user_id: UUID, account_id: UUID, ticker: str, reason: str) -> bool:
    expires = datetime.utcnow() + timedelta(days=TIER2_TTL_DAYS)
    try:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO ticker_tiers (user_id, account_id, ticker, tier, promoted_reason, expires_at)
                VALUES (%s, %s, %s, 'watchlist', %s, %s)
                ON CONFLICT (user_id, account_id, ticker) DO UPDATE SET
                  tier = CASE WHEN ticker_tiers.tier = 'holding' THEN 'holding' ELSE 'watchlist' END,
                  promoted_reason = EXCLUDED.promoted_reason,
                  expires_at = EXCLUDED.expires_at,
                  promoted_at = now()
                """,
                (str(user_id), str(account_id), ticker, reason, expires),
            )
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Tier 2 promotion failed for %s: %s", ticker, exc)
        return False


def promote(*, user_id: UUID, account_id: UUID, ticker: str, reason: str) -> bool:
    return _promote_to_tier_2(user_id=user_id, account_id=account_id, ticker=ticker, reason=reason)
