"""Universe browsing endpoints."""

from __future__ import annotations

import statistics
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ...db.client import get_db
from ...db.repositories import tickers as ticker_repo
from ...portfolio.snapshot import held_ratings
from ..deps import CurrentUserId, pagination

router = APIRouter()


@router.get("")
def list_universe(
    user_id: CurrentUserId,
    pag: dict = Depends(pagination),  # noqa: B008
    sector: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    sql = "SELECT * FROM tickers WHERE in_universe = TRUE"
    params: list[Any] = []
    if sector:
        sql += " AND sector = %s"
        params.append(sector)
    if search:
        sql += " AND (ticker ILIKE %s OR name ILIKE %s)"
        params.extend([f"%{search}%"] * 2)
    sql += " ORDER BY ticker LIMIT %s OFFSET %s"
    params.extend([pag["limit"], pag["offset"]])
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return {"items": rows, "limit": pag["limit"], "offset": pag["offset"]}


@router.get("/{ticker}")
def get_ticker(ticker: str, user_id: CurrentUserId) -> dict[str, Any]:
    row = ticker_repo.get_ticker(ticker.upper())
    if not row:
        raise HTTPException(status_code=404, detail="ticker not in universe")
    return row


@router.get("/{ticker}/anomalies")
def get_anomalies(ticker: str, user_id: CurrentUserId, limit: int = 20) -> list[dict[str, Any]]:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
                SELECT * FROM anomaly_scans
                WHERE ticker = %s
                ORDER BY scan_at DESC
                LIMIT %s
                """,
            (ticker.upper(), limit),
        )
        return cur.fetchall()


_STOCK_SUBFACTOR_KEYS = (
    "pe_ttm", "ps_ttm", "pb", "ev_ebitda", "fcf_yield",
    "roe", "roa", "gross_margin", "gross_margin_trend_3yr", "debt_to_equity", "interest_coverage",
    "revenue_growth_ttm", "revenue_cagr_3yr", "eps_growth_ttm", "fcf_growth_ttm",
    "return_12_1", "price_vs_200ma", "return_6m",
    "analyst_eps_revision_90d", "pt_change_90d", "short_interest_trend",
    "rsi_14", "distance_52w_high", "distance_52w_low", "bollinger_position",
)

_ETF_SUBFACTOR_KEYS = (
    "dividend_yield", "aum", "avg_dollar_volume",
    "three_year_avg_return", "return_12_1",
    "volatility_1y", "max_drawdown_1y",
)


def _median_stats(rows: list[dict[str, Any] | None], keys: tuple[str, ...]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for sf in keys:
        vals = [float(r[sf]) for r in rows if r and isinstance(r.get(sf), (int, float))]
        if len(vals) >= 3:
            out[sf] = {"median": statistics.median(vals), "n": len(vals)}
    return out


def _peer_stats_for_stock(sector: str | None, exclude_ticker: str) -> dict[str, dict[str, float]]:
    """Sector-bucketed peer medians (fall back to global cohort if sector has < 5 peers)."""
    if not sector:
        return {}
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (fs.ticker) fs.raw_features
            FROM factor_scores fs
            JOIN tickers t ON t.ticker = fs.ticker
            WHERE t.sector = %s AND t.is_etf = FALSE AND fs.ticker <> %s
            ORDER BY fs.ticker, fs.computed_at DESC
            """,
            (sector, exclude_ticker),
        )
        rows = [r["raw_features"] for r in cur.fetchall()]
        if len(rows) < 5:
            cur.execute(
                """
                SELECT DISTINCT ON (fs.ticker) fs.raw_features
                FROM factor_scores fs
                JOIN tickers t ON t.ticker = fs.ticker
                WHERE t.is_etf = FALSE AND fs.ticker <> %s
                ORDER BY fs.ticker, fs.computed_at DESC
                """,
                (exclude_ticker,),
            )
            rows = [r["raw_features"] for r in cur.fetchall()]
    return _median_stats(rows, _STOCK_SUBFACTOR_KEYS)


def _peer_stats_for_etf(exclude_ticker: str) -> dict[str, dict[str, float]]:
    """All-ETF cohort peer medians."""
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (fs.ticker) fs.raw_features
            FROM factor_scores fs
            JOIN tickers t ON t.ticker = fs.ticker
            WHERE t.is_etf = TRUE AND fs.ticker <> %s
            ORDER BY fs.ticker, fs.computed_at DESC
            """,
            (exclude_ticker,),
        )
        rows = [r["raw_features"] for r in cur.fetchall()]
    return _median_stats(rows, _ETF_SUBFACTOR_KEYS)


@router.get("/{ticker}/detail")
def get_ticker_detail(ticker: str, user_id: CurrentUserId) -> dict[str, Any]:
    """One-shot bundle for the per-ticker page: metadata, latest score,
    latest fundamentals, recent prices, holdings context if held."""
    tk = ticker.upper()
    info = ticker_repo.get_ticker(tk)
    if not info:
        raise HTTPException(status_code=404, detail="ticker not in universe")

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT computed_at, model_version, value_score, quality_score, growth_score,
                   momentum_score, sentiment_score, technical_score, composite_score,
                   composite_zscore, recommendation, confidence, raw_features
            FROM factor_scores WHERE ticker = %s ORDER BY computed_at DESC LIMIT 1
            """,
            (tk,),
        )
        latest_score = cur.fetchone()

        cur.execute(
            """
            SELECT fiscal_period, fiscal_year, reported_at, data, source
            FROM fundamentals WHERE ticker = %s ORDER BY reported_at DESC LIMIT 1
            """,
            (tk,),
        )
        latest_fundamentals = cur.fetchone()

        cur.execute(
            """
            SELECT date, close
            FROM prices_daily
            WHERE ticker = %s AND close IS NOT NULL AND close <> 'NaN'::float8
            ORDER BY date DESC LIMIT 260
            """,
            (tk,),
        )
        price_rows = list(reversed(cur.fetchall()))

        cur.execute(
            """
            SELECT p.id, p.account_id, p.shares, p.cost_basis, p.realized_gain,
                   p.target_weight_pct, p.acquired_at
            FROM positions p
            JOIN accounts a ON a.id = p.account_id
            WHERE p.ticker = %s AND a.user_id = %s
            """,
            (tk, str(user_id)),
        )
        position = cur.fetchone()

    latest_close = price_rows[-1]["close"] if price_rows else None
    held = held_ratings(user_id).get(tk)
    if latest_score and held:
        latest_score = {**latest_score, "recommendation": held}

    def _trailing_return(days: int) -> float | None:
        if not price_rows or latest_close is None or len(price_rows) <= days:
            return None
        prior = price_rows[-1 - days]["close"]
        if prior is None or float(prior) == 0:
            return None
        return (float(latest_close) - float(prior)) / float(prior) * 100

    if latest_score:
        peer_stats = (
            _peer_stats_for_etf(tk) if info.get("is_etf") else _peer_stats_for_stock(info.get("sector"), tk)
        )
    else:
        peer_stats = {}

    return {
        "ticker": tk,
        "info": info,
        "latest_score": latest_score,
        "latest_fundamentals": latest_fundamentals,
        "peer_stats": peer_stats,
        "prices": [{"date": r["date"].isoformat(), "close": float(r["close"])} for r in price_rows],
        "latest_close": float(latest_close) if latest_close is not None else None,
        "returns_pct": {
            "1d": _trailing_return(1),
            "5d": _trailing_return(5),
            "1m": _trailing_return(21),
            "6m": _trailing_return(126),
            "12m": _trailing_return(252),
        },
        "position": position,
    }
