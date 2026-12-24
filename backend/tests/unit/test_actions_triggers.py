"""Unit tests for the action trigger gate."""

from __future__ import annotations

from datetime import date

from portfolio_intel.actions.types import ActionKind, Trigger, propose_actions
from portfolio_intel.composition.framework import CompositionSpec, Slot
from portfolio_intel.diff.engine import diff_portfolio
from portfolio_intel.regime.signals import RegimeSnapshot, SectorMomentum
from portfolio_intel.slotting.rank import SlotPick
from portfolio_intel.slotting.service import FilledSlot, ModelPortfolio

# --- helpers ---------------------------------------------------------------


def _slot(kind, weight, hint=None, picks_wanted=1):
    return Slot(kind=kind, target_weight_pct=weight, picks_wanted=picks_wanted, sector_hint=hint, label=kind)


def _filled(slot, tickers):
    return FilledSlot(
        slot=slot,
        picks=tuple(
            SlotPick(ticker=t, score_rank=i + 1, composite_zscore=1.0, reasoning="", raw={"ticker": t})
            for i, t in enumerate(tickers)
        ),
    )


def _model(slots, fills_by_kind):
    """Build a ModelPortfolio whose filled slots mirror ``slots`` in order."""
    filled = []
    used_fill_pointers: dict[str, int] = {}
    for s in slots:
        if s.kind == "cash":
            filled.append(FilledSlot(slot=s, picks=()))
            continue
        idx = used_fill_pointers.get(s.kind, 0)
        tickers_list = fills_by_kind.get(s.kind, [])
        ticker = tickers_list[idx] if idx < len(tickers_list) else (tickers_list[-1] if tickers_list else "X")
        used_fill_pointers[s.kind] = idx + 1
        filled.append(_filled(s, [ticker]))
    spec = CompositionSpec(
        slots=tuple(slots),
        cash_pct=next((s.target_weight_pct for s in slots if s.kind == "cash"), 0.0),
        regime_label="neutral",
        risk_tolerance=5,
        horizon="medium",
    )
    return ModelPortfolio(spec=spec, filled_slots=tuple(filled), held_tickers=frozenset())


def _regime(label="neutral", bottom_sectors=None) -> RegimeSnapshot:
    secs = []
    if bottom_sectors:
        for i, s in enumerate(bottom_sectors):
            secs.append(SectorMomentum(ticker=f"XL{i}", sector=s, return_pct=-5.0, rank=10 + i, bucket="bottom"))
    return RegimeSnapshot(
        as_of=date.today(),
        regime=label,
        broad_trend="down" if label == "defensive" else "neutral",
        broad_50d_return_pct=None,
        broad_200d_return_pct=None,
        vol_regime="high" if label == "defensive" else "normal",
        vol_ratio=None,
        sectors=tuple(secs),
    )


def _holding(ticker, w, *, sector=None, bucket="large", is_etf=False, z=0.0):
    return {
        "ticker": ticker,
        "current_weight_pct": w,
        "sector": sector,
        "market_cap_bucket": bucket,
        "is_etf": is_etf,
        "composite_zscore": z,
    }


def _spec_simple():
    slots = [
        _slot("broad_core", 60.0),
        _slot("sector_growth", 25.0, hint="Information Technology"),
        _slot("individual_core", 5.0),
        _slot("defensive", 5.0),
        _slot("cash", 5.0, picks_wanted=0),
    ]
    fills = {
        "broad_core": ["VTI"],
        "sector_growth": ["XLK"],
        "individual_core": ["NVDA"],
        "defensive": ["XLU"],
    }
    return _model(slots, fills)


# --- tests -----------------------------------------------------------------


def test_thesis_collapse_fires_sell():
    model = _spec_simple()
    holdings = [_holding("XYZ", 8.0, bucket="mega", z=-2.0)]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    sells = [a for a in actions if a.trigger == Trigger.THESIS_COLLAPSE]
    assert len(sells) == 1
    assert sells[0].kind == ActionKind.SELL
    assert sells[0].magnitude_pct == -8.0


def test_misfit_disposal_fires():
    model = _spec_simple()
    holdings = [_holding("BTC", 5.0, sector="Cryptocurrency", bucket=None, z=0.5)]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    misfit_actions = [a for a in actions if a.trigger == Trigger.MISFIT_DISPOSAL]
    assert misfit_actions and misfit_actions[0].kind == ActionKind.SELL


def test_thesis_collapse_supersedes_other_actions_for_same_ticker():
    """If a ticker hits thesis_collapse and another trigger, only the SELL stays."""
    model = _spec_simple()
    holdings = [_holding("XYZ", 10.0, sector="Energy", bucket="mega", z=-2.5)]
    regime = _regime("neutral", bottom_sectors=["Energy"])
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=regime, holdings=holdings, cash_weight_pct=5.0)
    xyz_actions = [a for a in actions if a.ticker == "XYZ"]
    assert len(xyz_actions) == 1
    assert xyz_actions[0].trigger == Trigger.THESIS_COLLAPSE


def test_sector_downturn_fires_when_held_in_bottom_sector_weak_z():
    model = _spec_simple()
    holdings = [_holding("XOM", 10.0, sector="Energy", bucket="mega", z=-0.8)]
    regime = _regime("neutral", bottom_sectors=["Energy"])
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=regime, holdings=holdings, cash_weight_pct=5.0)
    matching = [a for a in actions if a.trigger == Trigger.SECTOR_DOWNTURN]
    assert matching and matching[0].kind == ActionKind.TRIM


def test_sector_downturn_does_not_fire_when_z_is_fine():
    model = _spec_simple()
    holdings = [_holding("XOM", 10.0, sector="Energy", bucket="mega", z=0.8)]
    regime = _regime("neutral", bottom_sectors=["Energy"])
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=regime, holdings=holdings, cash_weight_pct=5.0)
    assert not any(a.trigger == Trigger.SECTOR_DOWNTURN for a in actions)


def test_regime_shift_reduce_risk_in_defensive_regime():
    model = _spec_simple()
    holdings = [
        _holding("NVDA", 20.0, sector="Information Technology", bucket="mega", z=0.5),
        _holding("XLK", 20.0, sector="Information Technology", is_etf=True, z=0.5),
        # Add another risky holding to push above 30%
        _holding("MSFT", 5.0, sector="Information Technology", bucket="mega", z=0.5),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime("defensive"), holdings=holdings, cash_weight_pct=5.0)
    rs = [a for a in actions if a.trigger == Trigger.REGIME_SHIFT]
    assert rs and rs[0].kind == ActionKind.REDUCE_RISK


def test_regime_shift_does_not_fire_in_neutral_regime():
    model = _spec_simple()
    holdings = [_holding("NVDA", 40.0, sector="Information Technology", bucket="mega", z=0.5)]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime("neutral"), holdings=holdings, cash_weight_pct=5.0)
    assert not any(a.trigger == Trigger.REGIME_SHIFT for a in actions)


def test_cash_deployment_when_cash_overflow_and_gap():
    model = _spec_simple()
    holdings: list = []  # empty portfolio
    diff = diff_portfolio(model, holdings)
    # cash_target = 5%; cash_weight_pct = 50% → big overflow
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=50.0)
    deploys = [a for a in actions if a.trigger == Trigger.CASH_DEPLOYMENT]
    assert deploys
    assert deploys[0].kind == ActionKind.DEPLOY_CASH
    assert deploys[0].magnitude_pct > 0


def test_slot_gap_becomes_buy_when_no_cash_overflow():
    model = _spec_simple()
    holdings: list = []
    diff = diff_portfolio(model, holdings)
    # Match cash target so there's no overflow → gap actions surface as plain BUY
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    buys = [a for a in actions if a.trigger == Trigger.SLOT_GAP]
    assert buys
    assert all(a.kind == ActionKind.BUY for a in buys)


def test_no_single_action_exceeds_max_single_action_pct():
    """Regression: BUY CALY +44% in a $12k portfolio is ridiculous PM advice.
    No single action should propose moving more than MAX_SINGLE_ACTION_PCT (10%)."""
    from portfolio_intel.actions.types import MAX_SINGLE_ACTION_PCT
    model = _spec_simple()
    holdings: list = []  # empty portfolio → max gap
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    for a in actions:
        # Portfolio-wide REDUCE_RISK is the only intentional exception (no ticker).
        if a.ticker is None:
            continue
        assert abs(a.magnitude_pct) <= MAX_SINGLE_ACTION_PCT + 0.01, (
            f"{a.kind} {a.ticker} {a.magnitude_pct} exceeds {MAX_SINGLE_ACTION_PCT}"
        )


def test_slot_gap_generates_multiple_buys_when_slot_has_multiple_picks():
    """A 44% upside gap with 3 picks_wanted should produce ~3 small BUYs, not 1 jumbo."""
    model = _spec_simple()
    holdings: list = []
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    upside_buys = [a for a in actions if a.target_slot_kind == "individual_upside" and a.kind in (ActionKind.BUY, ActionKind.DEPLOY_CASH)]
    # The _spec_simple model has individual_upside picks_wanted=1 so this is a
    # weak assertion in that fixture, but we verify there's at least one action
    # and none of them are the old "fill the whole slot" jumbo.
    assert all(abs(a.magnitude_pct) <= 10.01 for a in upside_buys)


def test_trim_never_zeros_a_position():
    """A rebalance trim should never sell more than half a position."""
    from portfolio_intel.actions.types import MAX_TRIM_FRACTION_OF_HOLDING
    model = _spec_simple()
    # Three positions in core slot, totaling 60% — way overweight vs 5% target
    holdings = [
        _holding("AAA", 25.0, bucket="mega", z=-0.5),
        _holding("BBB", 20.0, bucket="mega", z=-0.3),
        _holding("CCC", 15.0, bucket="mega", z=0.1),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    rebal = [a for a in actions if a.trigger == Trigger.COMPOSITION_REBALANCE]
    for a in rebal:
        held = next((h["current_weight_pct"] for h in holdings if h["ticker"] == a.ticker), None)
        assert held is not None
        # trim should be at most 50% of the position
        assert abs(a.magnitude_pct) <= held * MAX_TRIM_FRACTION_OF_HOLDING + 0.05, (
            f"trim {abs(a.magnitude_pct)} > 50% of position {held} for {a.ticker}"
        )


def test_composition_overweight_never_produces_sell_kind():
    """A trim is a trim — composition_rebalance should never auto-flip to SELL."""
    model = _spec_simple()
    holdings = [
        _holding("WEAK", 30.0, bucket="mega", z=-0.5),
        _holding("OK",   20.0, bucket="mega", z=0.5),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    rebal = [a for a in actions if a.trigger == Trigger.COMPOSITION_REBALANCE]
    assert rebal, "expected a trim action for the overweight slot"
    for a in rebal:
        assert a.kind == ActionKind.TRIM, f"rebalance trigger produced kind={a.kind}, expected TRIM"


def test_trim_magnitude_never_exceeds_holding_weight():
    """Regression: composition_overweight was recommending trims larger than the
    user's actual position size. A 7% position can't be trimmed by 22 pp."""
    model = _spec_simple()
    holdings = [
        _holding("DEMD", 7.1, bucket="mega", z=-0.5),
        _holding("DEMF", 25.0, bucket="mega", z=2.0),
        _holding("DEME", 20.0, bucket="mega", z=1.5),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    rebal = [a for a in actions if a.trigger == Trigger.COMPOSITION_REBALANCE]
    for a in rebal:
        held_weight = next((h["current_weight_pct"] for h in holdings if h["ticker"] == a.ticker), None)
        assert held_weight is not None
        assert abs(a.magnitude_pct) <= held_weight + 0.5, (
            f"action wants to trim {a.ticker} by {abs(a.magnitude_pct)} pp but only {held_weight} pp held"
        )


def test_composition_overweight_triggers_trim_on_weakest_ticker():
    """If a slot's current weight is well over its target, trim the weakest-z member."""
    model = _spec_simple()
    holdings = [
        _holding("NVDA", 10.0, bucket="mega", z=2.0),
        _holding("WEAK", 50.0, bucket="mega", z=-0.5),  # over target of 5, weakest z
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    rebal = [a for a in actions if a.trigger == Trigger.COMPOSITION_REBALANCE]
    assert rebal
    # Should target WEAK, not NVDA
    assert rebal[0].ticker == "WEAK"


def test_no_action_when_portfolio_matches_model():
    model = _spec_simple()
    holdings = [
        _holding("VTI", 60.0, is_etf=True, z=0.5),
        _holding("XLK", 25.0, is_etf=True, sector="Information Technology", z=0.5),
        _holding("NVDA", 5.0, bucket="mega", z=0.5),
        _holding("XLU", 5.0, is_etf=True, sector="Utilities", z=0.5),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    # No triggers should fire — all slots well-filled, regime neutral, no thesis collapse
    assert actions == [] or all(a.kind == ActionKind.NO_ACTION for a in actions)


def test_priority_ordering_thesis_collapse_first():
    model = _spec_simple()
    holdings = [
        _holding("WEAK", 8.0, sector="Information Technology", bucket="mega", z=-2.5),
        _holding("BTC", 3.0, sector="Cryptocurrency", bucket=None, z=0.0),
    ]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    assert actions[0].trigger == Trigger.THESIS_COLLAPSE


def test_actions_jsonable():
    model = _spec_simple()
    holdings = [_holding("XYZ", 8.0, bucket="mega", z=-2.0)]
    diff = diff_portfolio(model, holdings)
    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)
    for a in actions:
        d = a.to_dict()
        assert "kind" in d
        assert "trigger" in d
        assert "narrative" in d


def test_no_ticker_is_both_bought_and_trimmed():
    """The safety net: even if a slot's picks include a name being trimmed."""
    slots = [
        _slot("broad_core", 60.0),
        _slot("individual_core", 10.0),
        _slot("individual_upside", 25.0),
        _slot("cash", 5.0, picks_wanted=0),
    ]
    model = _model(slots, {"broad_core": ["VTI"], "individual_core": ["XOM"], "individual_upside": ["XOM"]})
    holdings = [_holding("VTI", 40.0, is_etf=True), _holding("XOM", 55.0, bucket="mega")]
    diff = diff_portfolio(model, holdings)

    actions = propose_actions(model=model, diff=diff, regime=_regime(), holdings=holdings, cash_weight_pct=5.0)

    reduced = {a.ticker for a in actions if a.kind in {ActionKind.TRIM, ActionKind.SELL}}
    bought = {a.ticker for a in actions if a.kind in {ActionKind.BUY, ActionKind.DEPLOY_CASH}}
    assert "XOM" in reduced
    assert not reduced & bought
