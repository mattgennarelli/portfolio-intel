"""Build the prompt context payload for thesis generation.

Splits into three pieces for cache-friendliness:
  - cached_static: ticker identity, sector, recent filings (refresh weekly)
  - dynamic: latest factor scores, latest events, latest news
  - instruction: task-specific (e.g., "this is event-triggered, focus on the 8-K")
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from ..data.edgar_client import EdgarClient
from ..data.finnhub_client import FinnhubClient
from ..db.repositories import events as event_repo
from ..db.repositories import factor_scores as score_repo
from ..db.repositories import positions as position_repo
from ..db.repositories import theses as thesis_repo
from ..db.repositories import tickers as ticker_repo
from ..db.repositories import user_profiles as profile_repo
from ..portfolio.snapshot import account_snapshot

log = logging.getLogger(__name__)


def build(
    *,
    user_id: UUID,
    account_id: UUID,
    ticker: str,
    purpose: str = "tier1_nightly_thesis",
    trigger_reason: str | None = None,
) -> dict[str, str]:
    """Return a dict {cached_static, dynamic, instruction} for the LLM call."""
    info = ticker_repo.get_ticker(ticker) or {"ticker": ticker}
    profile = profile_repo.get_profile(user_id) or {}
    override = profile_repo.get_overrides(user_id, ticker) or {}
    score = score_repo.get_latest_score(ticker)
    prior_thesis = thesis_repo.get_current_thesis(user_id, ticker, account_id)
    recent_events = event_repo.list_recent_events(ticker, since=datetime.utcnow() - timedelta(days=60))
    positions = [p for p in position_repo.list_for_account(account_id) if p["ticker"] == ticker]
    position = positions[0] if positions else None
    if position:
        # The same weight the dashboard shows, so the thesis and the UI agree.
        current = next(
            (p["current_weight_pct"] for p in account_snapshot(account_id)["positions"] if p["ticker"] == ticker),
            None,
        )
        position = {**position, "current_weight_pct": None if current is None else round(current, 2)}

    cached_static = _cached_static_block(info, ticker)
    dynamic = _dynamic_block(score, recent_events, position, prior_thesis, profile, override)
    instruction = _instruction_block(purpose, trigger_reason, prior_thesis is not None)

    return {
        "cached_static": cached_static,
        "dynamic": dynamic,
        "instruction": instruction,
    }


def _cached_static_block(info: dict[str, Any], ticker: str) -> str:
    edgar = EdgarClient()
    fh = FinnhubClient()
    filings = edgar.get_recent_filings(ticker, since=(datetime.utcnow() - timedelta(days=180)).date())[:5]
    news = fh.get_company_news(ticker, since=(datetime.utcnow() - timedelta(days=30)).date())[:8]
    return _format_static(info, ticker, filings, news)


def _format_static(
    info: dict[str, Any], ticker: str, filings: list[dict[str, Any]], news: list[dict[str, Any]]
) -> str:
    """Pure formatting, shared with the eval harness so both send the same shape."""
    return json.dumps(
        {
            "identity": {
                "ticker": ticker,
                "name": info.get("name"),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "market_cap_value": info.get("market_cap_value"),
                "is_etf": info.get("is_etf", False),
            },
            "recent_filings": [
                {
                    "form": f.get("form"),
                    "filed_at": f.get("filed_at"),
                    "url": f.get("url"),
                    "items": f.get("items"),
                }
                for f in filings
            ],
            "recent_news_headlines": [
                {"headline": n.get("headline"), "source": n.get("source"), "url": n.get("url"), "published_at": n.get("published_at")}
                for n in news
            ],
        },
        indent=2,
        default=str,
    )


def _dynamic_block(
    score: dict[str, Any] | None,
    recent_events: list[dict[str, Any]],
    position: dict[str, Any] | None,
    prior_thesis: dict[str, Any] | None,
    profile: dict[str, Any],
    override: dict[str, Any],
) -> str:
    return json.dumps(
        {
            "factor_scores": {
                "value_score": _f(score, "value_score"),
                "quality_score": _f(score, "quality_score"),
                "growth_score": _f(score, "growth_score"),
                "momentum_score": _f(score, "momentum_score"),
                "sentiment_score": _f(score, "sentiment_score"),
                "technical_score": _f(score, "technical_score"),
                "composite_zscore": _f(score, "composite_zscore"),
                "recommendation_from_factor_engine": score.get("recommendation") if score else None,
                "confidence": _f(score, "confidence"),
                "factor_model_version": score.get("model_version") if score else None,
            },
            "recent_events": [
                {
                    "type": e.get("event_type"),
                    "occurred_at": e.get("occurred_at").isoformat() if e.get("occurred_at") else None,
                    "source": e.get("source"),
                    "materiality": _f(e, "materiality_score"),
                    "summary": (e.get("raw_data") or {}).get("description")
                    or (e.get("raw_data") or {}).get("title")
                    or None,
                }
                for e in recent_events[:25]
            ],
            "position_state": {
                "shares": str(position.get("shares")) if position and position.get("shares") is not None else None,
                "cost_basis": str(position.get("cost_basis")) if position and position.get("cost_basis") is not None else None,
                "current_weight_pct": str(position.get("current_weight_pct")) if position and position.get("current_weight_pct") is not None else None,
                "target_weight_pct": str(position.get("target_weight_pct")) if position and position.get("target_weight_pct") is not None else None,
                "weight_definitions": (
                    "current_weight_pct is the size of the position now, as a share of invested holdings "
                    "(cash excluded). target_weight_pct is the size the system suggests. Never state one as the other."
                ),
            } if position else None,
            "user_profile": {
                "themes": profile.get("themes"),
                "risk_tolerance": profile.get("risk_tolerance"),
                "time_horizon": profile.get("time_horizon"),
                "constraints": profile.get("constraints"),
                "max_single_position_pct": str(profile.get("max_single_position_pct")) if profile.get("max_single_position_pct") is not None else None,
            },
            "user_ticker_overrides": {
                "thesis_override": override.get("thesis_override"),
                "conviction_override": override.get("conviction_override"),
                "thesis_break_conditions": override.get("thesis_break_conditions"),
            } if override else None,
            "prior_thesis": {
                "generated_at": prior_thesis.get("generated_at").isoformat() if prior_thesis and prior_thesis.get("generated_at") else None,
                "recommendation": prior_thesis.get("recommendation") if prior_thesis else None,
                "headline": prior_thesis.get("headline") if prior_thesis else None,
                "thesis_break_conditions": prior_thesis.get("thesis_break_conditions") if prior_thesis else None,
            } if prior_thesis else None,
        },
        indent=2,
        default=str,
    )


def _instruction_block(purpose: str, trigger_reason: str | None, has_prior: bool) -> str:
    base = f"Generate a thesis for the ticker above. Purpose: {purpose}. "
    if trigger_reason:
        base += f"Triggered by: {trigger_reason}. "
    if has_prior:
        base += (
            "A prior thesis exists — populate `what_changed_since_last` explicitly. "
            "If nothing material has changed, say so directly and reaffirm the prior break conditions. "
        )
    base += (
        "Output JSON conforming exactly to the schema in the system prompt. "
        "Recommendation bucket is set by the factor engine — do not produce a different bucket; "
        "set `llm_disagreement` only if you believe a different bucket is right, and name that bucket."
    )
    return base


def _f(d: dict[str, Any] | None, k: str) -> float | None:
    if not d:
        return None
    v = d.get(k)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
