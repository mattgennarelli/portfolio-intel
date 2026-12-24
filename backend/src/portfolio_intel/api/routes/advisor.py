"""PM Advisor endpoints — composition view, action chips, lazy thesis."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...actions.service import build_advisor_view
from ...factors.recommend import NO_BUY_RATINGS
from ...portfolio.snapshot import held_ratings
from ...theses.lazy import get_or_describe, get_or_generate
from ..deps import CurrentUserId

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/picks")
def top_picks(
    user_id: CurrentUserId,
    sector: str | None = None,
    cap: str | None = None,           # mega | large | mid | small | all
    asset: str | None = None,         # stock | etf | all
    mode: str = "composite",          # composite | growth | value | quality | momentum | sentiment | technical | upside
    exclude_held: bool = True,
    limit: int = 20,
) -> dict[str, Any]:
    """Top picks from the scored universe, filterable by sector/cap/asset/factor.

    Pure data-driven — composition slots have no influence here. This is the
    "give me good stocks to buy right now" surface, separate from the
    composition gap analysis on /view.
    """
    from ...db.client import get_db

    limit = max(1, min(100, int(limit)))
    mode_to_sort = {
        "composite": "composite_zscore",
        "growth":    "growth_score",
        "value":     "value_score",
        "quality":   "quality_score",
        "momentum":  "momentum_score",
        "sentiment": "sentiment_score",
        "technical": "technical_score",
        # upside is a composite of growth + momentum + 0.5*z, computed in SQL
        "upside":    "(COALESCE(growth_score,0) + COALESCE(momentum_score,0) + 0.5*COALESCE(composite_zscore,0))",
    }
    sort_expr = mode_to_sort.get(mode, mode_to_sort["composite"])

    # "Top picks" is a buy list, so poorly rated tickers are left out.
    where: list[str] = ["t.in_universe = TRUE", "COALESCE(fs.recommendation, '') <> ALL(%s)"]
    params: list[Any] = [sorted(NO_BUY_RATINGS)]

    if sector and sector.lower() != "all":
        where.append("t.sector = %s")
        params.append(sector)
    if cap and cap.lower() != "all":
        where.append("t.market_cap_bucket = %s")
        params.append(cap.lower())
    if asset == "stock":
        where.append("t.is_etf = FALSE")
    elif asset == "etf":
        where.append("t.is_etf = TRUE")

    # Exclude held tickers if requested
    held_clause = ""
    if exclude_held:
        held_clause = """
            AND fs.ticker NOT IN (
              SELECT p.ticker FROM positions p
              JOIN accounts a ON a.id = p.account_id
              WHERE a.user_id = %s AND p.shares > 0
            )
        """
        params.append(str(user_id))

    # Mode-specific sort column needs to be non-null for the pick to qualify.
    if mode in ("growth", "value", "quality", "momentum", "sentiment", "technical"):
        where.append(f"{mode}_score IS NOT NULL")

    where_sql = " AND ".join(where)
    sql = f"""
        SELECT
          fs.ticker, t.name, t.sector, t.industry, t.is_etf, t.market_cap_bucket, t.market_cap_value,
          fs.composite_zscore, fs.recommendation, fs.confidence,
          fs.value_score, fs.quality_score, fs.growth_score,
          fs.momentum_score, fs.sentiment_score, fs.technical_score,
          lc.close AS latest_close,
          lc.date AS latest_close_date,
          CASE WHEN p30.close IS NOT NULL AND p30.close > 0 AND lc.close IS NOT NULL
               THEN (lc.close - p30.close) / p30.close * 100 ELSE NULL END AS return_30d_pct
        FROM (
          SELECT DISTINCT ON (ticker) ticker, composite_zscore, recommendation, confidence,
            value_score, quality_score, growth_score, momentum_score, sentiment_score, technical_score
          FROM factor_scores
          ORDER BY ticker, computed_at DESC
        ) fs
        JOIN tickers t ON t.ticker = fs.ticker
        LEFT JOIN LATERAL (
          SELECT close, date FROM prices_daily
          WHERE ticker = fs.ticker AND close IS NOT NULL AND close <> 'NaN'::float8
          ORDER BY date DESC LIMIT 1
        ) lc ON TRUE
        LEFT JOIN LATERAL (
          SELECT close FROM prices_daily
          WHERE ticker = fs.ticker AND date <= (CURRENT_DATE - INTERVAL '30 days')
            AND close IS NOT NULL AND close <> 'NaN'::float8
          ORDER BY date DESC LIMIT 1
        ) p30 ON TRUE
        WHERE {where_sql}
        {held_clause}
        ORDER BY {sort_expr} DESC NULLS LAST
        LIMIT {limit}
    """

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    def _f(v):
        if v is None:
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    held = {} if exclude_held else held_ratings(user_id)
    picks = []
    for r in rows:
        picks.append({
            "ticker": r["ticker"],
            "name": r.get("name"),
            "sector": r.get("sector"),
            "industry": r.get("industry"),
            "is_etf": bool(r.get("is_etf")),
            "market_cap_bucket": r.get("market_cap_bucket"),
            "market_cap_value": _f(r.get("market_cap_value")),
            "composite_zscore": _f(r.get("composite_zscore")),
            "recommendation": held.get(r["ticker"]) or r.get("recommendation"),
            "confidence": _f(r.get("confidence")),
            "factor_scores": {
                "value": _f(r.get("value_score")),
                "quality": _f(r.get("quality_score")),
                "growth": _f(r.get("growth_score")),
                "momentum": _f(r.get("momentum_score")),
                "sentiment": _f(r.get("sentiment_score")),
                "technical": _f(r.get("technical_score")),
            },
            "latest_close": _f(r.get("latest_close")),
            "return_30d_pct": _f(r.get("return_30d_pct")),
        })
    return {
        "picks": picks,
        "filters_applied": {
            "sector": sector or "all",
            "cap": cap or "all",
            "asset": asset or "all",
            "mode": mode,
            "exclude_held": exclude_held,
        },
    }


@router.get("/picks/facets")
def picks_facets(user_id: CurrentUserId) -> dict[str, Any]:
    """Return the distinct values usable in /picks filters (sectors, caps)."""
    from ...db.client import get_db
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT DISTINCT sector FROM tickers WHERE sector IS NOT NULL AND in_universe = TRUE ORDER BY sector")
        sectors = [r["sector"] for r in cur.fetchall()]
        cur.execute("SELECT DISTINCT market_cap_bucket FROM tickers WHERE market_cap_bucket IS NOT NULL AND in_universe = TRUE")
        caps = sorted({r["market_cap_bucket"] for r in cur.fetchall()})
    return {
        "sectors": sectors,
        "caps": caps,
        "assets": ["stock", "etf"],
        "modes": [
            ("composite", "Best overall"),
            ("upside",    "Upside (growth + momentum)"),
            ("growth",    "Highest growth"),
            ("momentum",  "Strongest momentum"),
            ("value",     "Best value"),
            ("quality",   "Highest quality"),
        ],
    }


@router.get("/view")
def advisor_view(user_id: CurrentUserId, account_id: UUID | None = None) -> dict[str, Any]:
    """The chatbot-first dashboard's primary GET.

    Returns: regime, composition spec, model portfolio, diff, proposed actions,
    portfolio health summary. One round-trip per page load.
    """
    try:
        view = build_advisor_view(user_id=user_id, account_id=account_id)
    except Exception as exc:
        log.exception("advisor_view build failed")
        raise HTTPException(status_code=500, detail=f"advisor build failed: {exc}") from exc
    return view.to_dict()


@router.get("/thesis/{ticker}")
def advisor_thesis(user_id: CurrentUserId, ticker: str) -> dict[str, Any]:
    """Full ticker detail bundle for the drawer.

    Returns the deterministic ThesisView (lead, stance, factor reasoning, plus
    cached LLM thesis if one exists) AND the surrounding context the user needs
    to make a decision: business info, position (if held), price snapshot,
    trailing returns, full factor breakdown, recent events, recent news. One
    round-trip — never calls the LLM (use POST /generate for that).
    """

    from ...db.client import get_db
    from ...db.repositories import tickers as ticker_repo

    tk = ticker.upper()
    view = get_or_describe(ticker=tk, user_id=user_id)
    info = ticker_repo.get_ticker(tk) or {}

    def _f(v):
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT computed_at, model_version, value_score, quality_score, growth_score,
                      momentum_score, sentiment_score, technical_score,
                      composite_zscore, recommendation, confidence, raw_features
               FROM factor_scores WHERE ticker = %s ORDER BY computed_at DESC LIMIT 1""",
            (tk,),
        )
        latest_score = cur.fetchone()

        # Up to 1 year of closes for the mini-chart
        cur.execute(
            """SELECT date, close FROM prices_daily
               WHERE ticker = %s AND close IS NOT NULL AND close <> 'NaN'::float8
               ORDER BY date DESC LIMIT 260""",
            (tk,),
        )
        price_rows = list(reversed(cur.fetchall()))

        # Position (if owned by this user)
        cur.execute(
            """SELECT p.shares, p.cost_basis, p.acquired_at, p.target_weight_pct, p.realized_gain
               FROM positions p JOIN accounts a ON a.id = p.account_id
               WHERE p.ticker = %s AND a.user_id = %s AND p.shares > 0
               LIMIT 1""",
            (tk, str(user_id)),
        )
        position = cur.fetchone()

        # Recent events for this ticker (last 90 days)
        cur.execute(
            """SELECT event_type, occurred_at, source, source_url, materiality_score, raw_data
               FROM events WHERE ticker = %s
                 AND occurred_at > now() - interval '90 days'
               ORDER BY occurred_at DESC LIMIT 10""",
            (tk,),
        )
        events = cur.fetchall()

        # Recent news (last 30 days, capped)
        cur.execute(
            """SELECT headline, url, published_at, source, summary, sentiment_score
               FROM news_articles WHERE ticker = %s
                 AND published_at > now() - interval '30 days'
               ORDER BY published_at DESC LIMIT 5""",
            (tk,),
        )
        news = cur.fetchall()

    latest_close = price_rows[-1]["close"] if price_rows else None

    def _trailing_return(days: int) -> float | None:
        if not price_rows or latest_close is None or len(price_rows) <= days:
            return None
        prior = price_rows[-1 - days]["close"]
        if prior is None or float(prior) == 0:
            return None
        return (float(latest_close) - float(prior)) / float(prior) * 100

    held = held_ratings(user_id).get(tk)
    bundle = view.to_dict()
    bundle.update({
        "info": {
            "name": info.get("name"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "is_etf": bool(info.get("is_etf")),
            "market_cap_bucket": info.get("market_cap_bucket"),
            "market_cap_value": _f(info.get("market_cap_value")),
        },
        "score": {
            "value":     _f(latest_score.get("value_score")) if latest_score else None,
            "quality":   _f(latest_score.get("quality_score")) if latest_score else None,
            "growth":    _f(latest_score.get("growth_score")) if latest_score else None,
            "momentum":  _f(latest_score.get("momentum_score")) if latest_score else None,
            "sentiment": _f(latest_score.get("sentiment_score")) if latest_score else None,
            "technical": _f(latest_score.get("technical_score")) if latest_score else None,
            "composite_zscore": _f(latest_score.get("composite_zscore")) if latest_score else None,
            "recommendation": latest_score.get("recommendation") if latest_score else None,
            "confidence": _f(latest_score.get("confidence")) if latest_score else None,
            "computed_at": (latest_score["computed_at"].isoformat() if latest_score and latest_score.get("computed_at") else None),
        },
        "price": {
            "latest_close": _f(latest_close),
            "return_1m_pct": _trailing_return(21),
            "return_3m_pct": _trailing_return(63),
            "return_6m_pct": _trailing_return(126),
            "return_1y_pct": _trailing_return(252),
            "history": [
                {"date": r["date"].isoformat(), "close": _f(r["close"])}
                for r in price_rows[-90:]  # 90d sparkline window
            ],
        },
        "position": {
            "shares": _f(position.get("shares")) if position else None,
            "cost_basis": _f(position.get("cost_basis")) if position else None,
            "market_value": (_f(position.get("shares")) * _f(latest_close)) if (position and latest_close) else None,
            "target_weight_pct": _f(position.get("target_weight_pct")) if position else None,
            "acquired_at": (position["acquired_at"].isoformat() if position and position.get("acquired_at") else None),
            "realized_gain": _f(position.get("realized_gain")) if position else None,
            "unrealized_pct": (
                ((_f(latest_close) - _f(position.get("cost_basis"))) / _f(position.get("cost_basis")) * 100)
                if position and position.get("cost_basis") and latest_close and float(position["cost_basis"]) > 0
                else None
            ),
        } if position else None,
        "events": [
            {
                "type": e["event_type"],
                "occurred_at": e["occurred_at"].isoformat() if e.get("occurred_at") else None,
                "source": e.get("source"),
                "source_url": e.get("source_url"),
                "materiality_score": _f(e.get("materiality_score")),
                "raw_data": e.get("raw_data"),
            }
            for e in events
        ],
        "news": [
            {
                "headline": n["headline"],
                "url": n["url"],
                "published_at": n["published_at"].isoformat() if n.get("published_at") else None,
                "source": n.get("source"),
                "summary": n.get("summary"),
                "sentiment_score": _f(n.get("sentiment_score")),
            }
            for n in news
        ],
    })
    if held:
        bundle["stance"] = held
        bundle["score"]["recommendation"] = held
    return bundle


class GenerateThesisBody(BaseModel):
    account_id: UUID
    trigger_reason: str | None = Field(default=None, max_length=240)


@router.post("/thesis/{ticker}/generate")
def advisor_thesis_generate(
    user_id: CurrentUserId,
    ticker: str,
    body: GenerateThesisBody,
) -> dict[str, Any]:
    """Opt-in LLM thesis generation. Single call. Cached for subsequent reads."""
    view = get_or_generate(
        ticker=ticker.upper(),
        user_id=user_id,
        account_id=body.account_id,
        trigger_reason=body.trigger_reason,
    )
    return view.to_dict()


class ActionStateBody(BaseModel):
    state: str = Field(..., pattern="^(acted|dismissed|snoozed|suggested)$")
    snooze_days: int | None = Field(default=None, ge=1, le=180)


@router.post("/actions/{action_id}/state")
def update_action_state(
    user_id: CurrentUserId,
    action_id: UUID,
    body: ActionStateBody,
) -> dict[str, Any]:
    """Transition an action_state row: acted / dismissed / snoozed."""
    from ...db.repositories import action_state as repo

    snoozed_until = None
    if body.state == "snoozed":
        snoozed_until = datetime.now(tz=UTC) + timedelta(days=body.snooze_days or 7)

    row = repo.mark_state(
        user_id=user_id,
        action_id=action_id,
        state=body.state,
        snoozed_until=snoozed_until,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="action_state row not found")
    return {"action": _serialize_row(row)}


@router.get("/actions")
def list_actions(user_id: CurrentUserId, include_terminal: bool = False) -> dict[str, Any]:
    """Surface persisted action_state rows. Excludes acted/dismissed by default."""
    from ...db.repositories import action_state as repo
    rows = repo.list_for_user(user_id, include_terminal=include_terminal)
    return {"actions": [_serialize_row(r) for r in rows]}


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for k, v in list(out.items()):
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif isinstance(v, UUID):
            out[k] = str(v)
    return out
