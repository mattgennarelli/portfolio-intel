"""Portfolio snapshot: target vs current per position + $ and share deltas.

The canonical "PM view" of an account. Used by the dashboard endpoint and by
nightly_tier1 to derive drift events. Reads from the most recent factor scores
(written by `score_universe`) and the latest close in `prices_daily`.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from ..db.client import get_db
from ..db.repositories import positions as position_repo
from ..db.repositories import transactions as tx_repo
from ..factors.recommend import bucket_for_zscore


def held_rating(position: dict[str, Any]) -> str | None:
    """The rating for someone who owns this, computed on read.

    `factor_scores` stores one position-neutral rating per ticker. For a held
    stock the bucket also depends on how far this account is from its target.
    Funds keep the stored rating.
    """
    if position["is_etf"] or position["composite_zscore"] is None or not position["shares"]:
        return position["recommendation"]
    return bucket_for_zscore(position["composite_zscore"], held=True, drift_pp=position["drift_pp"])


def held_ratings(user_id: UUID) -> dict[str, str]:
    """{ticker: held-aware rating} across the user's accounts, first account wins."""
    ratings: dict[str, str] = {}
    accounts = dict.fromkeys(str(p["account_id"]) for p in position_repo.list_for_user(user_id))
    for account_id in accounts:
        for p in account_snapshot(UUID(account_id))["positions"]:
            if p["shares"] > 0 and p["recommendation"]:
                ratings.setdefault(p["ticker"], p["recommendation"])
    return ratings


def account_snapshot(account_id: UUID) -> dict[str, Any]:
    """Return per-position target/current/drift + portfolio totals.

    Shape:
        {
          "account_id": str,
          "portfolio_value": float,
          "target_sum_pct": float,
          "cash_headroom_pct": float,        # max(0, 100 - target_sum)
          "over_allocated_pct": float,       # max(0, target_sum - 100)
          "positions": [
            {ticker, shares, target_weight_pct, current_weight_pct, drift_pp,
             market_value, target_dollars, dollar_delta, share_delta,
             price, recommendation, composite_zscore, theme_weights}
          ],
        }
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            WITH latest_close AS (
                SELECT DISTINCT ON (ticker) ticker, close
                FROM prices_daily
                WHERE close IS NOT NULL AND close <> 'NaN'::float8
                ORDER BY ticker, date DESC
            ),
            latest_score AS (
                SELECT DISTINCT ON (ticker)
                    ticker, composite_zscore, recommendation
                FROM factor_scores
                ORDER BY ticker, computed_at DESC
            )
            SELECT
              p.id,
              p.ticker,
              p.shares,
              p.target_weight_pct,
              p.cost_basis,
              p.realized_gain,
              p.acquired_at,
              t.theme_weights,
              t.market_cap_bucket,
              t.is_etf,
              lc.close AS price,
              ls.composite_zscore,
              ls.recommendation
            FROM positions p
            LEFT JOIN tickers t ON t.ticker = p.ticker
            LEFT JOIN latest_close lc ON lc.ticker = p.ticker
            LEFT JOIN latest_score ls ON ls.ticker = p.ticker
            WHERE p.account_id = %(account_id)s
            ORDER BY p.ticker
            """,
            {"account_id": str(account_id)},
        )
        rows = cur.fetchall()

    positions = []
    for r in rows:
        shares = float(r["shares"] or 0)
        price = float(r["price"]) if r["price"] is not None else None
        market_value = (shares * price) if price is not None else None
        positions.append(
            {
                "id": str(r["id"]),
                "ticker": r["ticker"],
                "shares": shares,
                "price": price,
                "market_value": market_value,
                "target_weight_pct": float(r["target_weight_pct"]) if r["target_weight_pct"] is not None else None,
                "composite_zscore": float(r["composite_zscore"]) if r["composite_zscore"] is not None else None,
                "recommendation": r["recommendation"],
                "theme_weights": r["theme_weights"],
                "market_cap_bucket": r["market_cap_bucket"],
                "is_etf": bool(r["is_etf"]),
                "cost_basis": float(r["cost_basis"]) if r["cost_basis"] is not None else None,
                "realized_gain": float(r["realized_gain"] or 0),
            }
        )

    portfolio_value = sum(p["market_value"] for p in positions if p["market_value"] is not None)
    target_sum = sum(p["target_weight_pct"] for p in positions if p["target_weight_pct"] is not None)

    for p in positions:
        if portfolio_value > 0 and p["market_value"] is not None:
            p["current_weight_pct"] = p["market_value"] / portfolio_value * 100
        else:
            p["current_weight_pct"] = None
        if p["target_weight_pct"] is not None and p["current_weight_pct"] is not None:
            p["drift_pp"] = p["current_weight_pct"] - p["target_weight_pct"]
        else:
            p["drift_pp"] = None
        if p["target_weight_pct"] is not None and portfolio_value > 0:
            target_dollars = p["target_weight_pct"] / 100.0 * portfolio_value
            p["target_dollars"] = target_dollars
            mv = p["market_value"] or 0
            p["dollar_delta"] = target_dollars - mv
            p["share_delta"] = p["dollar_delta"] / p["price"] if p["price"] else None
        else:
            p["target_dollars"] = None
            p["dollar_delta"] = None
            p["share_delta"] = None
        p["recommendation"] = held_rating(p)

    cash_balance = float(tx_repo.cash_balance(account_id))
    total_deposits = float(tx_repo.total_deposits(account_id))
    total_realized = sum(p["realized_gain"] for p in positions)

    return {
        "account_id": str(account_id),
        "portfolio_value": portfolio_value,
        "cash_balance": cash_balance,
        "total_deposits": total_deposits,
        "total_realized_gain": total_realized,
        "account_value": portfolio_value + cash_balance,
        "target_sum_pct": target_sum,
        "cash_headroom_pct": max(0.0, 100.0 - target_sum),
        "over_allocated_pct": max(0.0, target_sum - 100.0),
        "positions": positions,
    }
