"""Action types + the deterministic ``propose_actions`` rule engine.

Pure: takes a ``ModelPortfolio``, ``DiffReport``, ``RegimeSnapshot`` and the raw
holdings list. Returns an ordered list of ``Action``s. No DB, no LLM. The
service layer (in ``service.py``) handles persistence and DB lookups.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ..diff.engine import DiffReport, Misfit, Overlap
from ..regime.signals import RegimeSnapshot
from ..slotting.service import ModelPortfolio

# ---------------------------------------------------------------------------
# Thresholds — tune in shadow validation.
# ---------------------------------------------------------------------------

# Held position whose composite z falls to here is treated as a thesis collapse
# regardless of drift or alternatives. Matches DOWNSIDE_ZERO_Z in target_weights.
THESIS_COLLAPSE_Z = -1.5

# Held position in a bottom-bucket sector also flagged if z below this.
SECTOR_DOWNTURN_Z = -0.5

# Slot is "overweight" when current > target * OVERWEIGHT_RATIO.
OVERWEIGHT_RATIO = 1.5

# When we trim, we trim TOWARD this multiple of target — not all the way. Lets
# a slot stay moderately overweight rather than triggering a full rebalance on
# every breach. A real PM lets positions drift inside a tolerance band.
TRIM_TARGET_RATIO = 1.2

# Cash slot overflow that triggers a deployment when paired with a gap.
CASH_OVERFLOW_PCT = 3.0

# A slot gap must imply at least this much shortfall to surface as an action.
GAP_MIN_SHORTFALL_PCT = 3.0

# Defensive-regime trigger: portfolio risk weight (sector + upside) above this
# absolute pct in a defensive regime fires a REDUCE_RISK action.
DEFENSIVE_RISK_THRESHOLD_PCT = 30.0

# Position-sizing discipline. A single BUY/TRIM/SELL action never proposes
# moving more than this much of the portfolio at once. A PM scales in/out
# rather than going all-in on one trade. To deploy more than this, the
# advisor surfaces multiple smaller actions over multiple sessions.
MAX_SINGLE_ACTION_PCT = 10.0

# A single position never exceeds this much of the portfolio regardless of
# slot share. Mirrors the IPS "max_single_position_pct" but applies even when
# the IPS field is unset (sensible default for any portfolio).
DEFAULT_MAX_SINGLE_POSITION_PCT = 15.0

# A composition_rebalance trim is never larger than this fraction of the
# holding being trimmed. "Take some off the table, see how it lands" — never
# zero a position in a single rebalance action. A full exit is a different
# decision (thesis collapse, misfit) that goes through a different trigger.
MAX_TRIM_FRACTION_OF_HOLDING = 0.5


class ActionKind(str, Enum):  # noqa: UP042
    BUY = "BUY"
    SELL = "SELL"
    TRIM = "TRIM"
    REDUCE_RISK = "REDUCE_RISK"
    DEPLOY_CASH = "DEPLOY_CASH"
    NO_ACTION = "NO_ACTION"


class Trigger(str, Enum):  # noqa: UP042
    THESIS_COLLAPSE = "thesis_collapse"
    SECTOR_DOWNTURN = "sector_downturn"
    REGIME_SHIFT = "regime_shift"
    BETTER_ALTERNATIVE = "better_alternative"
    CASH_DEPLOYMENT = "cash_deployment"
    COMPOSITION_REBALANCE = "composition_rebalance"
    MISFIT_DISPOSAL = "misfit_disposal"
    SLOT_GAP = "slot_gap"


@dataclass(frozen=True)
class Action:
    """A single proposed action.

    Attributes:
        kind: BUY / SELL / TRIM / etc.
        trigger: which trigger produced this action.
        ticker: ticker the action targets, or None for portfolio-wide actions.
        target_slot_kind: composition slot this action affects (or None for portfolio-wide).
        magnitude_pct: suggested change to ticker/slot weight in percentage points.
            Positive for BUY/DEPLOY_CASH, negative for SELL/TRIM/REDUCE_RISK.
        narrative: short human-readable explanation suitable for the UI.
        alternatives: candidate tickers the system considered, for transparency.
        priority: integer rank (lower = higher priority).
        composite_zscore: z-score at decision time, when relevant.
    """

    kind: ActionKind
    trigger: Trigger
    ticker: str | None
    target_slot_kind: str | None
    magnitude_pct: float
    narrative: str
    alternatives: tuple[str, ...] = field(default_factory=tuple)
    priority: int = 100
    composite_zscore: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "trigger": self.trigger.value,
            "ticker": self.ticker,
            "target_slot_kind": self.target_slot_kind,
            "magnitude_pct": round(self.magnitude_pct, 2),
            "narrative": self.narrative,
            "alternatives": list(self.alternatives),
            "priority": self.priority,
            "composite_zscore": self.composite_zscore,
        }


# ---------------------------------------------------------------------------
# Trigger implementations
# ---------------------------------------------------------------------------


def _thesis_collapse_actions(holdings: list[dict[str, Any]]) -> list[Action]:
    out: list[Action] = []
    for h in holdings:
        z = h.get("composite_zscore")
        try:
            zf = float(z) if z is not None else None
        except (TypeError, ValueError):
            zf = None
        if zf is not None and zf <= THESIS_COLLAPSE_Z:
            w = float(h.get("current_weight_pct") or 0.0)
            out.append(Action(
                kind=ActionKind.SELL,
                trigger=Trigger.THESIS_COLLAPSE,
                ticker=h["ticker"],
                target_slot_kind=None,
                magnitude_pct=-w,
                narrative=(
                    f"{h['ticker']} composite z is {zf:+.2f}σ — well below the "
                    f"thesis-collapse line ({THESIS_COLLAPSE_Z:+.1f}σ). Exit recommended."
                ),
                priority=10,
                composite_zscore=zf,
            ))
    return out


def _misfit_actions(misfits: tuple[Misfit, ...]) -> list[Action]:
    out: list[Action] = []
    for m in misfits:
        # Misfits from excluded sectors are always full sells.
        out.append(Action(
            kind=ActionKind.SELL,
            trigger=Trigger.MISFIT_DISPOSAL,
            ticker=m.ticker,
            target_slot_kind=None,
            magnitude_pct=-m.current_weight_pct,
            narrative=(
                f"{m.ticker} does not fit your composition: {m.reason}. "
                f"Currently {m.current_weight_pct:.1f}% of portfolio."
            ),
            priority=30,
            composite_zscore=m.composite_zscore,
        ))
    return out


def _sector_downturn_actions(
    holdings: list[dict[str, Any]],
    regime: RegimeSnapshot,
) -> list[Action]:
    if not regime.sectors:
        return []
    bottom_sectors = {s.sector for s in regime.sectors if s.bucket == "bottom"}
    out: list[Action] = []
    for h in holdings:
        sec = h.get("sector")
        if sec not in bottom_sectors:
            continue
        z = h.get("composite_zscore")
        try:
            zf = float(z) if z is not None else None
        except (TypeError, ValueError):
            zf = None
        if zf is None or zf > SECTOR_DOWNTURN_Z:
            continue
        w = float(h.get("current_weight_pct") or 0.0)
        out.append(Action(
            kind=ActionKind.TRIM,
            trigger=Trigger.SECTOR_DOWNTURN,
            ticker=h["ticker"],
            target_slot_kind=None,
            magnitude_pct=-w * 0.5,
            narrative=(
                f"{h['ticker']} is in {sec}, a bottom-momentum sector in the current regime, "
                f"with weak conviction (z {zf:+.2f}σ). Trim by ~half."
            ),
            priority=20,
            composite_zscore=zf,
        ))
    return out


def _regime_shift_actions(
    holdings: list[dict[str, Any]],
    regime: RegimeSnapshot,
    spec_risk_pct: float,
) -> list[Action]:
    """Defensive regime + high risk weight → portfolio-wide REDUCE_RISK."""
    if regime.regime != "defensive":
        return []
    # Risk-heavy = anything except broad ETFs, defensive ETFs, cash equivalents.
    # We approximate "risk_weight" as the held weight of non-BROAD_CORE, non-DEFENSIVE.
    from ..slotting.rank import BROAD_CORE_TICKERS, DEFENSIVE_ETFS, DEFENSIVE_SECTORS
    safe_tickers = set(BROAD_CORE_TICKERS) | set(DEFENSIVE_ETFS)
    risk_weight = 0.0
    for h in holdings:
        tk = str(h.get("ticker") or "").upper()
        sec = h.get("sector")
        w = float(h.get("current_weight_pct") or 0.0)
        if tk in safe_tickers:
            continue
        if sec in DEFENSIVE_SECTORS:
            continue
        risk_weight += w
    if risk_weight < DEFENSIVE_RISK_THRESHOLD_PCT:
        return []
    target_reduction = round(risk_weight - DEFENSIVE_RISK_THRESHOLD_PCT, 2)
    if target_reduction <= 0:
        return []
    return [Action(
        kind=ActionKind.REDUCE_RISK,
        trigger=Trigger.REGIME_SHIFT,
        ticker=None,
        target_slot_kind=None,
        magnitude_pct=-target_reduction,
        narrative=(
            f"Regime is defensive (broad {regime.broad_trend}, vol {regime.vol_regime}). "
            f"Portfolio carries {risk_weight:.1f}% in risk assets — reduce by ~{target_reduction:.1f}% toward cash/defensive."
        ),
        priority=15,
    )]


def _composition_overweight_actions(diff: DiffReport, model: ModelPortfolio) -> list[Action]:
    """Slot kinds whose held weight > target × OVERWEIGHT_RATIO → propose a partial trim.

    A real PM doesn't rebalance to target on every refresh — they trim toward a
    tolerance band. We trim toward target × TRIM_TARGET_RATIO (mildly overweight)
    instead of all the way to target.

    Each individual trim is capped at MAX_SINGLE_ACTION_PCT (you scale out, you
    don't dump). A composition trim NEVER becomes a SELL — kind stays TRIM even
    when the trim approaches the position's full weight. A full exit is a
    different decision (thesis collapse, misfit) and goes through a different
    trigger.
    """
    by_slot: dict[str, float] = {}
    held_per_slot: dict[str, list[Overlap]] = {}
    for o in diff.overlaps:
        by_slot[o.slot_kind] = by_slot.get(o.slot_kind, 0.0) + o.current_weight_pct
        held_per_slot.setdefault(o.slot_kind, []).append(o)
    target_by_slot: dict[str, float] = {}
    for fs in model.filled_slots:
        target_by_slot[fs.slot.kind] = target_by_slot.get(fs.slot.kind, 0.0) + fs.slot.target_weight_pct

    out: list[Action] = []
    for kind, current in by_slot.items():
        target = target_by_slot.get(kind, 0.0)
        if target <= 0 or current <= target * OVERWEIGHT_RATIO:
            continue
        # Trim toward (target × TRIM_TARGET_RATIO), not all the way to target.
        trim_destination = target * TRIM_TARGET_RATIO
        excess_remaining = current - trim_destination
        candidates = sorted(
            held_per_slot.get(kind, []),
            key=lambda o: (o.composite_zscore if o.composite_zscore is not None else 0.0),
        )
        MIN_TRIM_PP = 1.0  # noqa: N806
        for c in candidates:
            if excess_remaining <= MIN_TRIM_PP:
                break
            holding_weight = max(0.0, float(c.current_weight_pct))
            if holding_weight <= 0:
                continue
            # Cap the trim at (a) the remaining excess, (b) MAX_SINGLE_ACTION_PCT,
            # and (c) MAX_TRIM_FRACTION_OF_HOLDING — "take some off the table, see
            # how it lands". Never zero a position via rebalance math alone.
            max_for_this_holding = holding_weight * MAX_TRIM_FRACTION_OF_HOLDING
            trim_amount = min(excess_remaining, MAX_SINGLE_ACTION_PCT, max_for_this_holding)
            trim_amount = round(trim_amount, 2)
            if trim_amount < MIN_TRIM_PP:
                continue
            narrative = (
                f"{kind.replace('_', ' ')} slot is overweight ({current:.1f}% vs target {target:.1f}%, "
                f"trim band {trim_destination:.1f}%). Trim {c.ticker} by {trim_amount:.1f} pp — "
                f"leaves a {holding_weight - trim_amount:.1f}% position."
            )
            out.append(Action(
                kind=ActionKind.TRIM,
                trigger=Trigger.COMPOSITION_REBALANCE,
                ticker=c.ticker,
                target_slot_kind=kind,
                magnitude_pct=-trim_amount,
                narrative=narrative,
                priority=40,
                composite_zscore=c.composite_zscore,
            ))
            excess_remaining -= trim_amount
    return out


def _slot_gap_actions(
    diff: DiffReport,
    cash_pct: float,
    cash_target_pct: float,
) -> list[Action]:
    """Each meaningful gap surfaces one or more incremental BUYs.

    A PM doesn't deploy 44% of the portfolio into a single ticker. We split a
    multi-pick gap across the slot's picks, and cap any single action at
    MAX_SINGLE_ACTION_PCT. If the slot has 3 picks_wanted and a 30% shortfall,
    that becomes three BUY actions of 10% each — not one BUY of 30%.

    If the user has overflowing cash, the same logic applies but the kind is
    DEPLOY_CASH (priority 25). Otherwise plain BUYs (priority 50).
    """
    out: list[Action] = []
    cash_overflow = max(0.0, cash_pct - cash_target_pct - CASH_OVERFLOW_PCT)
    cash_left = cash_overflow

    for g in diff.gaps:
        if g.shortfall_pct < GAP_MIN_SHORTFALL_PCT:
            continue
        picks = list(g.recommended_picks)
        if not picks:
            continue

        # How much each pick should get: the slot's per-pick target weight,
        # capped at MAX_SINGLE_ACTION_PCT. For an upside slot of 44% across 3
        # picks_wanted, per-pick target is ~14.7% → clamped to 10%.
        picks_wanted = max(1, g.slot.picks_wanted or 1)
        per_pick_target = g.target_weight_pct / picks_wanted
        per_pick = min(per_pick_target, MAX_SINGLE_ACTION_PCT, DEFAULT_MAX_SINGLE_POSITION_PCT)

        # Produce as many BUYs as we can without exceeding the slot shortfall.
        remaining = g.shortfall_pct
        for pick in picks[:picks_wanted]:
            if remaining <= GAP_MIN_SHORTFALL_PCT:
                break
            buy_amount = round(min(per_pick, remaining), 2)
            if buy_amount <= 0:
                continue
            # Decide BUY vs DEPLOY_CASH
            if cash_left >= buy_amount * 0.5:  # majority can come from cash
                kind = ActionKind.DEPLOY_CASH
                trigger = Trigger.CASH_DEPLOYMENT
                cash_left -= buy_amount
                priority = 25
                source_note = (
                    f"funded from {cash_pct:.1f}% cash (target {cash_target_pct:.1f}%)"
                )
            else:
                kind = ActionKind.BUY
                trigger = Trigger.SLOT_GAP
                priority = 50
                source_note = "fund from a corresponding trim elsewhere"
            alternatives = [p for p in picks if p != pick][:4]
            narrative = (
                f"{g.slot.kind.replace('_', ' ')} is under-filled "
                f"({g.current_weight_pct:.1f}% of target {g.target_weight_pct:.1f}%). "
                f"Start a {buy_amount:.1f}% position in {pick} — {source_note}. "
                f"This is one step in building the slot, not the whole position."
            )
            out.append(Action(
                kind=kind,
                trigger=trigger,
                ticker=pick,
                target_slot_kind=g.slot.kind,
                magnitude_pct=buy_amount,
                narrative=narrative,
                alternatives=tuple(alternatives),
                priority=priority,
            ))
            remaining -= buy_amount
    return out


def propose_actions(
    *,
    model: ModelPortfolio,
    diff: DiffReport,
    regime: RegimeSnapshot,
    holdings: list[dict[str, Any]],
    cash_weight_pct: float = 0.0,
) -> list[Action]:
    """Run all triggers and return a priority-sorted list of actions.

    Args:
        model: model portfolio (composition + fills).
        diff: diff report between model and holdings.
        regime: regime snapshot (drives sector/macro triggers).
        holdings: raw holdings rows (for thesis-collapse / sector / risk checks).
        cash_weight_pct: actual cash share of total portfolio value (pct).

    Returns:
        list[Action] sorted by priority ascending (higher priority first), then
        magnitude descending. Empty list when nothing fires — that's a valid
        "PM has nothing for you today" outcome.
    """
    cash_target = next(
        (s.target_weight_pct for s in model.spec.slots if s.kind == "cash"),
        0.0,
    )
    spec_risk_pct = sum(
        s.target_weight_pct for s in model.spec.slots
        if s.kind in {"sector_growth", "individual_core", "individual_upside"}
    )

    actions: list[Action] = []
    actions.extend(_thesis_collapse_actions(holdings))
    actions.extend(_misfit_actions(diff.misfits))
    actions.extend(_sector_downturn_actions(holdings, regime))
    actions.extend(_regime_shift_actions(holdings, regime, spec_risk_pct))
    actions.extend(_composition_overweight_actions(diff, model))
    actions.extend(_slot_gap_actions(diff, cash_weight_pct, cash_target))

    # Dedup by (ticker, trigger) — we already do per-trigger checks but the
    # same ticker can plausibly hit two triggers (e.g. thesis collapse AND
    # sector downturn). Keep the higher-priority entry.
    by_key: dict[tuple[str | None, Trigger], Action] = {}
    for a in actions:
        key = (a.ticker, a.trigger)
        if key not in by_key or by_key[key].priority > a.priority:
            by_key[key] = a

    # Also: if a ticker has THESIS_COLLAPSE, drop other actions for the same
    # ticker — full SELL supersedes a partial TRIM.
    collapsed_tickers = {a.ticker for a in by_key.values() if a.trigger == Trigger.THESIS_COLLAPSE}
    deduped = [
        a for a in by_key.values()
        if a.trigger == Trigger.THESIS_COLLAPSE or a.ticker not in collapsed_tickers
    ]

    # Never tell the user to buy what another trigger says to reduce.
    reducing = {a.ticker for a in deduped if a.kind in {ActionKind.SELL, ActionKind.TRIM}}
    consistent = [
        a for a in deduped
        if not (a.kind in {ActionKind.BUY, ActionKind.DEPLOY_CASH} and a.ticker in reducing)
    ]

    return sorted(consistent, key=lambda a: (a.priority, -abs(a.magnitude_pct)))
