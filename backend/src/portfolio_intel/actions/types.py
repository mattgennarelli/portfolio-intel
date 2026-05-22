"""Action types + the deterministic ``propose_actions`` rule engine.

Pure: takes a ``ModelPortfolio``, ``DiffReport``, ``RegimeSnapshot`` and the raw
holdings list. Returns an ordered list of ``Action``s. No DB, no LLM. The
service layer (in ``service.py``) handles persistence and DB lookups.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ..diff.engine import DiffReport, Misfit, Overlap, SlotGap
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

# Cash slot overflow that triggers a deployment when paired with a gap.
CASH_OVERFLOW_PCT = 3.0

# A slot gap must imply at least this much shortfall to surface as an action.
GAP_MIN_SHORTFALL_PCT = 3.0

# Defensive-regime trigger: portfolio risk weight (sector + upside) above this
# absolute pct in a defensive regime fires a REDUCE_RISK action.
DEFENSIVE_RISK_THRESHOLD_PCT = 30.0


class ActionKind(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    TRIM = "TRIM"
    REDUCE_RISK = "REDUCE_RISK"
    DEPLOY_CASH = "DEPLOY_CASH"
    NO_ACTION = "NO_ACTION"


class Trigger(str, Enum):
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
    """Slot kinds whose held weight > target × OVERWEIGHT_RATIO → trim the slot.

    A trim is bounded by the position's own weight (you can't sell more than
    you own). If a single position can't absorb the excess, generate multiple
    trim actions in weakest-z-first order until the slot is back to target.
    """
    # Aggregate held weight per slot kind from overlaps.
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
        excess_remaining = current - target
        # Trim weakest-z holdings first, capped at each holding's own weight.
        candidates = sorted(
            held_per_slot.get(kind, []),
            key=lambda o: (o.composite_zscore if o.composite_zscore is not None else 0.0),
        )
        # Round-trip threshold: don't bother surfacing a trim action under 0.5 pp
        # — slot reaches "close enough" via subsequent trims.
        MIN_TRIM_PP = 0.5
        for c in candidates:
            if excess_remaining <= MIN_TRIM_PP:
                break
            holding_weight = max(0.0, float(c.current_weight_pct))
            if holding_weight <= 0:
                continue
            trim_amount = min(excess_remaining, holding_weight)
            trim_amount = round(trim_amount, 2)
            if trim_amount < MIN_TRIM_PP:
                continue
            full_exit = trim_amount >= holding_weight - 0.05
            narrative = (
                f"{kind.replace('_', ' ')} slot is overweight ({current:.1f}% vs target {target:.1f}%). "
                f"{'Sell' if full_exit else 'Trim'} {c.ticker} by {trim_amount:.1f} pp"
                f"{' (full exit)' if full_exit else ''}."
            )
            out.append(Action(
                kind=ActionKind.SELL if full_exit else ActionKind.TRIM,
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
    """Each meaningful gap surfaces a BUY (or DEPLOY_CASH if cash is overflowing)."""
    out: list[Action] = []
    cash_overflow = max(0.0, cash_pct - cash_target_pct - CASH_OVERFLOW_PCT)
    cash_left = cash_overflow
    for g in diff.gaps:
        if g.shortfall_pct < GAP_MIN_SHORTFALL_PCT:
            continue
        picks = g.recommended_picks
        pick = picks[0] if picks else None
        if pick is None:
            continue
        # If we have surplus cash, this is a DEPLOY_CASH at the picked ticker.
        if cash_left > 1.0:
            allocate = min(cash_left, g.shortfall_pct)
            cash_left -= allocate
            out.append(Action(
                kind=ActionKind.DEPLOY_CASH,
                trigger=Trigger.CASH_DEPLOYMENT,
                ticker=pick,
                target_slot_kind=g.slot.kind,
                magnitude_pct=allocate,
                narrative=(
                    f"Cash is {cash_pct:.1f}% (target {cash_target_pct:.1f}%) and "
                    f"{g.slot.kind.replace('_', ' ')} is under-filled by {g.shortfall_pct:.1f}%. "
                    f"Deploy ~{allocate:.1f}% into {pick}."
                ),
                alternatives=picks[1:4],
                priority=25,
            ))
        else:
            out.append(Action(
                kind=ActionKind.BUY,
                trigger=Trigger.SLOT_GAP,
                ticker=pick,
                target_slot_kind=g.slot.kind,
                magnitude_pct=g.shortfall_pct,
                narrative=(
                    f"{g.slot.kind.replace('_', ' ')} is under-filled "
                    f"({g.current_weight_pct:.1f}% of target {g.target_weight_pct:.1f}%). "
                    f"Add {pick} as the leading candidate."
                ),
                alternatives=picks[1:4],
                priority=50,
            ))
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

    return sorted(deduped, key=lambda a: (a.priority, -abs(a.magnitude_pct)))
