"""LLM-based proportional theme classifier for a ticker (ADR 011 rev 5).

Lazy: invoked only when a ticker enters a sized-recommendation path
(tier-2 promotion, tier-1 entry, dashboard chat). Result is cached forever
on `tickers.theme_weights` and refreshed only on company-change events.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from ..db.client import get_db
from ..db.repositories import tickers as ticker_repo
from ..llm.client import LLMClient
from .themes import KNOWN_THEMES

log = logging.getLogger(__name__)

CLASSIFIER_VERSION = "v1-haiku4.5"


SYSTEM = (
    "You assign a public company's revenue/risk exposure across a fixed set of "
    "investment themes. Themes are not mutually exclusive — a single company can "
    "span multiple themes proportionally (e.g. DemoAlpha is ~70% ai/tech, ~30% defense). "
    "Use only these themes: "
    + ", ".join(sorted(KNOWN_THEMES))
    + ". Output strict JSON: "
    '{"weights": {"<theme>": <0-1 float>, ...}, "confidence": <0-1 float>, "rationale": "<one sentence>"}. '
    "Shares must sum to ~1.0 (within 0.02). Omit themes with share < 0.05. "
    'For broad-market ETFs use {"broad": 1.0}. No prose outside JSON.'
)


def classify(
    ticker: str,
    *,
    name: str | None = None,
    business_description: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Classify a ticker's theme exposure proportionally.

    Returns: {"weights": {theme: share}, "confidence": float, "rationale": str}.
    Cached: if `tickers.theme_weights` is populated and force is False, returns the cache.
    """
    cached = ticker_repo.get_ticker(ticker)
    if cached and cached.get("theme_weights") and not force:
        return {
            "weights": cached["theme_weights"],
            "confidence": None,
            "rationale": "cached",
            "cached": True,
        }

    if not business_description:
        business_description = _fetch_business_description(ticker)
    company_name = name or (cached.get("name") if cached else None) or ticker

    instruction = (
        f"Company: {company_name} ({ticker})\n"
        f"Business: {business_description or '(no description available)'}\n\n"
        "Assign proportional theme weights."
    )

    llm = LLMClient()
    result = llm.call(
        purpose="theme_classification",
        system_prompt=SYSTEM,
        cached_static_context="",
        dynamic_context="",
        instruction=instruction,
        max_tokens=512,
        temperature=0.0,
        ticker=ticker,
    )
    parsed = _parse_json(result["text"])
    weights = _normalize_weights(parsed.get("weights", {}))
    confidence = float(parsed.get("confidence") or 0.0)
    rationale = parsed.get("rationale") or ""

    _persist(ticker, weights)
    return {"weights": weights, "confidence": confidence, "rationale": rationale, "cached": False}


def _fetch_business_description(ticker: str) -> str | None:
    """Use yfinance longBusinessSummary as the input. Best-effort; returns None on failure."""
    try:
        import yfinance as yf

        info = yf.Ticker(ticker).info or {}
        desc = info.get("longBusinessSummary") or info.get("shortBusinessSummary")
        return desc
    except Exception as exc:  # noqa: BLE001
        log.warning("yfinance business description fetch failed for %s: %s", ticker, exc)
        return None


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _normalize_weights(raw: dict[str, Any]) -> dict[str, float]:
    cleaned: dict[str, float] = {}
    for k, v in raw.items():
        key = str(k).strip().lower()
        if key not in KNOWN_THEMES:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f < 0.05:
            continue
        cleaned[key] = f
    total = sum(cleaned.values())
    if total <= 0:
        return {"broad": 1.0}
    return {k: round(v / total, 4) for k, v in cleaned.items()}


def _persist(ticker: str, weights: dict[str, float]) -> None:
    from psycopg.types.json import Json

    with get_db() as conn:
        conn.execute(
            """
            UPDATE tickers SET
              theme_weights = %s,
              theme_classifier_version = %s,
              theme_classified_at = now()
            WHERE ticker = %s
            """,
            (Json(weights), CLASSIFIER_VERSION, ticker),
        )
