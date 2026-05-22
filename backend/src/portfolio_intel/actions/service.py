"""Top-level advisor service.

Glues all the PM-advisor layers together for a single-call API surface:

  build_advisor_view(user_id) →
    regime  → composition  → slot-fill  → diff  → propose_actions → persist  → return

This is the only function the API route should need to call.

Behavior:
  - When persistence fails (e.g. DB issue), the function still returns the
    in-memory advisor view — the API path stays functional even when the
    audit table is unavailable.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from ..composition.framework import CompositionSpec, compose
from ..diff.engine import DiffReport, diff_portfolio
from ..regime.signals import RegimeSnapshot
from ..slotting.service import ModelPortfolio, fill_composition
from .state import dedupe_key, merge_proposals
from .types import Action, propose_actions


log = logging.getLogger(__name__)


@dataclass(frozen=True)
class AdvisorView:
    """Single bundle the API returns."""

    user_id: str
    account_id: str | None
    regime: RegimeSnapshot
    composition: CompositionSpec
    model: ModelPortfolio
    diff: DiffReport
    actions: tuple[Action, ...]
    persisted_action_ids: tuple[str, ...] = field(default_factory=tuple)
    portfolio_value: float = 0.0
    cash_balance: float = 0.0
    cash_weight_pct: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "account_id": self.account_id,
            "regime": self.regime.to_dict(),
            "composition": self.composition.to_dict(),
            "model": self.model.to_dict(),
            "diff": self.diff.to_dict(),
            "actions": [a.to_dict() for a in self.actions],
            "persisted_action_ids": list(self.persisted_action_ids),
            "portfolio_value": self.portfolio_value,
            "cash_balance": self.cash_balance,
            "cash_weight_pct": self.cash_weight_pct,
        }


def _live_prices(tickers: list[str]) -> dict[str, float | None]:
    """Best-effort live price overlay via yfinance fast_info.

    Mirrors what /portfolio/live-prices already does for /holdings, so the
    advisor view reflects intra-day prices instead of last-close. Soft-fails
    per-ticker — any failures fall back to the prices_daily close.
    """
    if not tickers:
        return {}
    try:
        import yfinance as yf
    except ImportError:  # pragma: no cover
        return {}
    out: dict[str, float | None] = {}
    for t in tickers:
        try:
            info = yf.Ticker(t).fast_info
            price = getattr(info, "last_price", None)
            out[t] = float(price) if price is not None else None
        except Exception as exc:  # noqa: BLE001
            log.warning("live price fetch failed for %s: %s", t, exc)
            out[t] = None
    return out


def _account_holdings(account_id: UUID, *, use_live_prices: bool = True) -> tuple[list[dict[str, Any]], float, float]:
    """Return (holdings list shaped for diff/triggers, portfolio_value, cash_balance).

    When ``use_live_prices`` is True (the default), overlays intra-day prices
    from yfinance on top of the prices_daily snapshot so portfolio value isn't
    stale during market hours.
    """
    from ..portfolio.snapshot import account_snapshot
    snap = account_snapshot(account_id)
    positions = snap.get("positions") or []

    live_overlay: dict[str, float | None] = {}
    if use_live_prices and positions:
        live_overlay = _live_prices([p["ticker"] for p in positions])

    # Recompute market_value + weights using live prices where available.
    enriched = []
    portfolio_value = 0.0
    for p in positions:
        live = live_overlay.get(p["ticker"])
        price = live if live is not None else p.get("price")
        shares = float(p.get("shares") or 0)
        mv = (shares * float(price)) if (price is not None and shares > 0) else (p.get("market_value") or 0.0)
        enriched.append((p, float(mv) if mv else 0.0))
        portfolio_value += float(mv) if mv else 0.0

    out: list[dict[str, Any]] = []
    for p, mv in enriched:
        current_weight_pct = (mv / portfolio_value * 100.0) if portfolio_value > 0 else 0.0
        out.append({
            "ticker": p["ticker"],
            "current_weight_pct": current_weight_pct,
            "sector": (p.get("raw_features") or {}).get("sector") if isinstance(p.get("raw_features"), dict) else None,
            "is_etf": bool(p.get("is_etf")),
            "market_cap_bucket": p.get("market_cap_bucket"),
            "composite_zscore": p.get("composite_zscore"),
        })

    # Sector on positions snapshot isn't always populated — re-enrich from tickers table.
    try:
        from ..db.repositories import tickers as ticker_repo
        for h in out:
            if h.get("sector"):
                continue
            meta = ticker_repo.get_ticker(h["ticker"]) or {}
            h["sector"] = meta.get("sector")
            if not h.get("market_cap_bucket"):
                h["market_cap_bucket"] = meta.get("market_cap_bucket")
            if h.get("is_etf") is None:
                h["is_etf"] = bool(meta.get("is_etf"))
    except Exception as exc:  # pragma: no cover
        log.warning("ticker meta enrichment failed: %s", exc)

    cash_balance = float(snap.get("cash_balance", 0.0))
    return out, portfolio_value, cash_balance


def _persist_actions(
    *,
    user_id: UUID,
    account_id: UUID | None,
    proposals: list[Action],
) -> list[str]:
    """Upsert actions into action_state. Returns persisted ids in proposal order.

    Existing acted/dismissed rows are NOT touched, and stale (no-longer-proposed)
    rows are auto-cleared so the UI surface stays current.
    """
    try:
        from ..db.repositories import action_state as repo
    except Exception as exc:  # pragma: no cover
        log.warning("action_state repo unavailable: %s", exc)
        return []
    try:
        existing = repo.list_for_user(user_id, include_terminal=True)
    except Exception as exc:
        log.warning("action_state list_for_user failed (table may not exist yet): %s", exc)
        return []

    decisions = merge_proposals(proposals=proposals, existing=existing)
    ids: list[str] = []
    stale_keys: list[str] = []
    for d in decisions:
        if d.kind == "stale":
            stale_keys.append(d.dedupe_key)
            continue
        if d.action is None:
            continue
        payload = d.action.to_dict()
        payload["dedupe_key"] = d.dedupe_key
        try:
            row_id = repo.upsert_from_action(user_id=user_id, account_id=account_id, action=payload)
            ids.append(row_id)
        except Exception as exc:
            log.warning("action_state upsert failed for %s: %s", d.dedupe_key, exc)
    if stale_keys:
        try:
            repo.mark_stale(user_id=user_id, dedupe_keys=stale_keys)
        except Exception as exc:
            log.warning("action_state mark_stale failed: %s", exc)
    return ids


def build_advisor_view(
    *,
    user_id: UUID,
    account_id: UUID | None = None,
    persist: bool = True,
) -> AdvisorView:
    """Single-call advisor pipeline. Use from API routes."""
    from ..db.repositories import positions as position_repo
    from ..db.repositories import user_profiles as profile_repo
    from ..regime.service import get_regime_snapshot

    # Resolve account
    positions_for_user = position_repo.list_for_user(user_id)
    if account_id is None and positions_for_user:
        account_id = positions_for_user[0]["account_id"]

    profile = profile_repo.get_profile(user_id) or {}
    regime = get_regime_snapshot()
    spec = compose(profile=profile, regime=regime)
    model = fill_composition(spec, user_id=user_id)

    holdings: list[dict[str, Any]]
    portfolio_value = 0.0
    cash_balance = 0.0
    if account_id is not None:
        holdings, portfolio_value, cash_balance = _account_holdings(account_id)
    else:
        holdings = []
    total = portfolio_value + cash_balance
    cash_pct = (cash_balance / total * 100.0) if total > 0 else 0.0

    excluded_sectors = {s for s in (profile.get("constraints") or []) if isinstance(s, str)}
    diff_report = diff_portfolio(model, holdings, excluded_sectors=excluded_sectors)

    actions = propose_actions(
        model=model,
        diff=diff_report,
        regime=regime,
        holdings=holdings,
        cash_weight_pct=cash_pct,
    )

    persisted_ids: list[str] = []
    if persist:
        try:
            persisted_ids = _persist_actions(user_id=user_id, account_id=account_id, proposals=actions)
        except Exception as exc:  # pragma: no cover
            log.warning("action persistence failed (continuing): %s", exc)

    return AdvisorView(
        user_id=str(user_id),
        account_id=str(account_id) if account_id else None,
        regime=regime,
        composition=spec,
        model=model,
        diff=diff_report,
        actions=tuple(actions),
        persisted_action_ids=tuple(persisted_ids),
        portfolio_value=portfolio_value,
        cash_balance=cash_balance,
        cash_weight_pct=cash_pct,
    )
