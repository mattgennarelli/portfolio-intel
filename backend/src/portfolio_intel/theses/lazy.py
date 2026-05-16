"""Universe-wide lazy thesis: every ticker that surfaces has *something* to show.

Two surfaces:

  - ``describe(ticker)`` — deterministic. No LLM. Returns a ``ThesisView`` built
    from `tickers` metadata + `factor_scores`. Always works. Used to seed the
    chatbot/UI before any LLM call happens.

  - ``get_or_generate(...)`` — checks for a cached thesis in ``theses`` first,
    returning the cached row if present. Only when the caller explicitly opts
    in does this trigger ``generate_thesis`` (one LLM call). The default for
    the API surface is OPT-IN — overnight scripts and bulk operations are
    blocked by the existing cost guard.

A ``ThesisView`` always leads with "what this is" — see ``_lead_from_meta`` —
because per the redesign decision, "A PM wouldn't recommend something without
saying what it is first."
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ThesisView:
    """The UI-facing view for a single ticker thesis.

    Always-present fields:
      ticker, name, lead, stance, factor_reasoning, source

    LLM-augmented fields (only when a cached/freshly-generated thesis exists):
      headline, narrative, bull_case, bear_case, thesis_break_conditions
    """

    ticker: str
    name: str | None
    lead: str
    stance: str  # STRONG_BUY | BUY | HOLD | AVOID | STRONG_AVOID | NO_DATA
    factor_reasoning: str
    source: str  # "cached" | "deterministic_only" | "generated"
    headline: str | None = None
    narrative: str | None = None
    bull_case: str | None = None
    bear_case: str | None = None
    thesis_break_conditions: tuple[str, ...] = field(default_factory=tuple)
    composite_zscore: float | None = None
    confidence: float | None = None
    thesis_status: str | None = None
    generated_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "name": self.name,
            "lead": self.lead,
            "stance": self.stance,
            "factor_reasoning": self.factor_reasoning,
            "source": self.source,
            "headline": self.headline,
            "narrative": self.narrative,
            "bull_case": self.bull_case,
            "bear_case": self.bear_case,
            "thesis_break_conditions": list(self.thesis_break_conditions),
            "composite_zscore": self.composite_zscore,
            "confidence": self.confidence,
            "thesis_status": self.thesis_status,
            "generated_at": self.generated_at,
        }


# ---------------------------------------------------------------------------
# Deterministic builders — no LLM, no DB. Unit-testable in isolation.
# ---------------------------------------------------------------------------


def _lead_from_meta(meta: dict[str, Any]) -> str:
    """Build a 1-2 sentence "what this is" lead from ticker metadata.

    Fallbacks at every step so we always produce *something*.
    """
    ticker = meta.get("ticker", "this ticker")
    name = meta.get("name") or ticker
    is_etf = bool(meta.get("is_etf"))
    sector = meta.get("sector") or ""
    industry = meta.get("industry") or ""
    bucket = (meta.get("market_cap_bucket") or "").lower()

    if is_etf:
        if sector:
            return f"{name} ({ticker}) is an exchange-traded fund focused on the {sector} sector."
        return f"{name} ({ticker}) is a broadly diversified exchange-traded fund."

    cap_phrase = {
        "mega": "a mega-cap",
        "large": "a large-cap",
        "mid": "a mid-cap",
        "small": "a small-cap",
        "micro": "a micro-cap",
    }.get(bucket, "a publicly traded")

    if sector and industry:
        return f"{name} ({ticker}) is {cap_phrase} {industry.lower()} company in the {sector} sector."
    if sector:
        return f"{name} ({ticker}) is {cap_phrase} company in the {sector} sector."
    return f"{name} ({ticker}) is {cap_phrase} publicly listed company."


def _stance_from_z(z: float | None) -> str:
    if z is None:
        return "NO_DATA"
    if z > 1.5:
        return "STRONG_BUY"
    if z > 0.75:
        return "BUY"
    if z > -0.25:
        return "HOLD"
    if z > -0.75:
        return "AVOID"
    return "STRONG_AVOID"


_GROUP_LABELS = {
    "value_score": "value",
    "quality_score": "quality",
    "growth_score": "growth",
    "momentum_score": "momentum",
    "sentiment_score": "analyst sentiment",
    "technical_score": "technicals",
}


def _factor_reasoning(score: dict[str, Any] | None) -> str:
    """Deterministic 1-line factor summary. Mirrors the candidates 'why' style."""
    if not score:
        return "No factor score available yet — will refresh on next universe scan."
    groups: list[tuple[str, float]] = []
    for k, label in _GROUP_LABELS.items():
        v = score.get(k)
        if v is None:
            continue
        try:
            groups.append((label, float(v)))
        except (TypeError, ValueError):
            continue
    if not groups:
        return "No usable factor groups available."
    groups.sort(key=lambda kv: abs(kv[1]), reverse=True)
    top = groups[:2]
    parts: list[str] = []
    for label, z in top:
        if abs(z) < 0.25:
            continue
        adj = "strong" if abs(z) >= 1.0 else "moderate"
        direction = "tailwind" if z > 0 else "headwind"
        parts.append(f"{adj} {label} {direction} ({z:+.2f}σ)")
    if not parts:
        return "Factor signals are inconclusive (all groups within ±0.25σ)."
    return "; ".join(parts) + "."


def describe(
    *,
    ticker: str,
    ticker_meta: dict[str, Any] | None = None,
    score: dict[str, Any] | None = None,
) -> ThesisView:
    """Pure deterministic builder. Pass metadata + score, get a ThesisView."""
    meta = dict(ticker_meta or {})
    meta.setdefault("ticker", ticker)
    lead = _lead_from_meta(meta)
    z = score.get("composite_zscore") if score else None
    z_f: float | None
    try:
        z_f = float(z) if z is not None else None
    except (TypeError, ValueError):
        z_f = None
    stance = _stance_from_z(z_f)
    reasoning = _factor_reasoning(score)
    return ThesisView(
        ticker=ticker,
        name=meta.get("name"),
        lead=lead,
        stance=stance,
        factor_reasoning=reasoning,
        source="deterministic_only",
        composite_zscore=z_f,
        confidence=float(score["confidence"]) if score and score.get("confidence") is not None else None,
    )


# ---------------------------------------------------------------------------
# DB-aware accessors — only touched when called from the API layer.
# ---------------------------------------------------------------------------


def _ticker_meta(ticker: str) -> dict[str, Any]:
    from ..db.repositories import tickers as ticker_repo
    try:
        meta = ticker_repo.get_ticker(ticker) or {}
    except Exception as exc:  # pragma: no cover - DB errors degrade gracefully
        log.warning("ticker meta lookup failed for %s: %s", ticker, exc)
        meta = {}
    return meta


def _latest_score(ticker: str) -> dict[str, Any] | None:
    from ..db.repositories import factor_scores as score_repo
    try:
        return score_repo.get_latest_score(ticker)
    except Exception as exc:  # pragma: no cover
        log.warning("factor score lookup failed for %s: %s", ticker, exc)
        return None


def _current_thesis(user_id: UUID, ticker: str) -> dict[str, Any] | None:
    from ..db.repositories import theses as thesis_repo
    try:
        return thesis_repo.get_current_thesis(user_id, ticker)
    except Exception as exc:  # pragma: no cover
        log.warning("thesis lookup failed for %s: %s", ticker, exc)
        return None


def _attach_cached_thesis(view: ThesisView, row: dict[str, Any]) -> ThesisView:
    """Layer the cached thesis fields onto a deterministic view, preserving the lead."""
    return ThesisView(
        ticker=view.ticker,
        name=view.name,
        lead=view.lead,  # keep the deterministic lead — leads with "what this is"
        stance=view.stance,
        factor_reasoning=view.factor_reasoning,
        source="cached",
        headline=row.get("headline"),
        narrative=row.get("narrative"),
        bull_case=row.get("bull_case"),
        bear_case=row.get("bear_case"),
        thesis_break_conditions=tuple(row.get("thesis_break_conditions") or ()),
        composite_zscore=view.composite_zscore,
        confidence=view.confidence,
        thesis_status=row.get("status"),
        generated_at=(
            row["generated_at"].isoformat() if hasattr(row.get("generated_at"), "isoformat") else row.get("generated_at")
        ),
    )


def get_or_describe(
    *,
    ticker: str,
    user_id: UUID,
) -> ThesisView:
    """Return cached thesis if present, otherwise deterministic. Never generates."""
    meta = _ticker_meta(ticker)
    score = _latest_score(ticker)
    view = describe(ticker=ticker, ticker_meta=meta, score=score)
    cached = _current_thesis(user_id, ticker)
    if cached:
        return _attach_cached_thesis(view, cached)
    return view


def get_or_generate(
    *,
    ticker: str,
    user_id: UUID,
    account_id: UUID,
    trigger_reason: str | None = None,
) -> ThesisView:
    """Return cached thesis if present; otherwise generate one (single LLM call).

    Caller MUST have a legitimate reason — this is gated behind the action
    surface (e.g. the user clicked "tell me more"). Never call from bulk paths.
    """
    meta = _ticker_meta(ticker)
    score = _latest_score(ticker)
    view = describe(ticker=ticker, ticker_meta=meta, score=score)
    cached = _current_thesis(user_id, ticker)
    if cached:
        return _attach_cached_thesis(view, cached)
    # No cached thesis — generate one. Lazy import so unit tests that don't use
    # generation can import this module without hauling in the LLM client.
    try:
        from .generate import generate_thesis
        row = generate_thesis(
            user_id=user_id,
            account_id=account_id,
            ticker=ticker,
            purpose="tier1_event_triggered_thesis",
            trigger_reason=trigger_reason or "lazy_first_surface",
        )
    except Exception as exc:
        log.warning("lazy thesis generation failed for %s: %s — returning deterministic", ticker, exc)
        return view
    out = _attach_cached_thesis(view, row)
    # Override source to "generated" since this run produced it.
    return ThesisView(
        ticker=out.ticker,
        name=out.name,
        lead=out.lead,
        stance=out.stance,
        factor_reasoning=out.factor_reasoning,
        source="generated",
        headline=out.headline,
        narrative=out.narrative,
        bull_case=out.bull_case,
        bear_case=out.bear_case,
        thesis_break_conditions=out.thesis_break_conditions,
        composite_zscore=out.composite_zscore,
        confidence=out.confidence,
        thesis_status=out.thesis_status,
        generated_at=out.generated_at,
    )
