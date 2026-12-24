"""A ticker rated AVOID, SELL or STRONG_SELL is never suggested as a buy."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from portfolio_intel.actions.types import ActionKind, propose_actions
from portfolio_intel.composition.framework import CompositionSpec, Slot
from portfolio_intel.diff.engine import diff_portfolio
from portfolio_intel.factors.recommend import NO_BUY_RATINGS
from portfolio_intel.regime.signals import RegimeSnapshot
from portfolio_intel.slotting.service import fill_composition

BUY_KINDS = {ActionKind.BUY.value, ActionKind.DEPLOY_CASH.value}
DEMO = Path(__file__).resolve().parents[3] / "frontend" / "demo-data"


def _row(ticker: str, rating: str) -> dict:
    return {
        "ticker": ticker,
        "recommendation": rating,
        "composite_zscore": 0.0,
        "is_etf": True,
        "sector": "Health Care",
        "latest_close": 100.0,
    }


@pytest.mark.parametrize("rating", sorted(NO_BUY_RATINGS))
def test_poorly_rated_ticker_is_not_picked_or_bought(rating: str) -> None:
    # XLV is the first choice for the defensive slot, so only its rating can keep it out.
    spec = CompositionSpec(
        slots=(Slot(kind="defensive", target_weight_pct=20.0, picks_wanted=2),),
        cash_pct=0.0,
        regime_label="neutral",
        risk_tolerance=5,
        horizon="medium",
    )
    model = fill_composition(spec, pool=[_row("XLV", rating), _row("VYM", "HOLD")])
    assert [p.ticker for s in model.filled_slots for p in s.picks] == ["VYM"]

    regime = RegimeSnapshot(
        as_of=date(2026, 1, 1), regime="neutral", broad_trend="neutral",
        broad_50d_return_pct=None, broad_200d_return_pct=None,
        vol_regime="normal", vol_ratio=None, sectors=(),
    )
    actions = propose_actions(model=model, diff=diff_portfolio(model, []), regime=regime, holdings=[])
    buys = [a for a in actions if a.kind.value in BUY_KINDS]
    assert buys
    assert all(a.ticker != "XLV" and "XLV" not in a.alternatives for a in buys)


def test_demo_snapshot_suggests_no_poorly_rated_buy() -> None:
    def rating(ticker: str) -> str:
        return json.loads((DEMO / "detail" / f"{ticker}.json").read_text())["latest_score"]["recommendation"]

    view = json.loads((DEMO / "advisor-view.json").read_text())
    suggested = {p["ticker"] for s in view["model"]["filled_slots"] for p in s["picks"]}
    for action in view["actions"]:
        if action["kind"] in BUY_KINDS:
            suggested |= {action["ticker"], *action["alternatives"]}
    for picks in json.loads((DEMO / "picks.json").read_text()).values():
        suggested |= {p["ticker"] for p in picks}

    assert {t: rating(t) for t in suggested if rating(t) in NO_BUY_RATINGS} == {}
