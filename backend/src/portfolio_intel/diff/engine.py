"""Pure diff between a model portfolio and current holdings.

A "holding" here is a dict with at least:
  - ticker
  - current_weight_pct
  - sector
  - is_etf
  - market_cap_bucket  (optional; defaults to "large")
  - composite_zscore   (optional; used by action layer downstream)

The diff is deterministic and DB-free — pass in the model portfolio and the
list of holdings, get back a ``DiffReport``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..composition.framework import Slot
from ..slotting.rank import BROAD_CORE_TICKERS, DEFENSIVE_ETFS, DEFENSIVE_SECTORS
from ..slotting.service import ModelPortfolio


# A held position is treated as "in the slot" if its weight is at least this
# fraction of the slot's target. Below that it's flagged as an under-fill.
UNDERFILL_RATIO = 0.50

# Pure gap (no holdings at all in a non-cash slot) always surfaces as a gap.
# A small drift up vs. target doesn't matter for the BUY/SELL decision — it's
# resolved by rebalance, not by recommendation.


@dataclass(frozen=True)
class SlotGap:
    """A slot whose current realized weight is below target.

    Attributes:
        slot: the composition slot.
        target_weight_pct: target weight (mirrors slot).
        current_weight_pct: aggregated current weight of holdings mapped to this slot.
        shortfall_pct: target - current, > 0 implies a buy direction.
        recommended_picks: tickers the slot-filler proposed (top-ranked first).
        held_in_slot: tickers from current holdings that already partially fill the slot.
    """

    slot: Slot
    target_weight_pct: float
    current_weight_pct: float
    shortfall_pct: float
    recommended_picks: tuple[str, ...]
    held_in_slot: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot.to_dict(),
            "target_weight_pct": self.target_weight_pct,
            "current_weight_pct": round(self.current_weight_pct, 2),
            "shortfall_pct": round(self.shortfall_pct, 2),
            "recommended_picks": list(self.recommended_picks),
            "held_in_slot": list(self.held_in_slot),
        }


@dataclass(frozen=True)
class Misfit:
    """A holding that doesn't map cleanly to any slot."""

    ticker: str
    current_weight_pct: float
    reason: str
    composite_zscore: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "current_weight_pct": round(self.current_weight_pct, 2),
            "reason": self.reason,
            "composite_zscore": self.composite_zscore,
        }


@dataclass(frozen=True)
class Overlap:
    """A holding that aligns with a slot."""

    ticker: str
    slot_kind: str
    current_weight_pct: float
    slot_target_weight_pct: float
    composite_zscore: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "slot_kind": self.slot_kind,
            "current_weight_pct": round(self.current_weight_pct, 2),
            "slot_target_weight_pct": self.slot_target_weight_pct,
            "composite_zscore": self.composite_zscore,
        }


@dataclass(frozen=True)
class HoldingFit:
    """Where a single holding lands in the model. Used internally + exported for debugging."""

    ticker: str
    slot_kind: str | None  # None → misfit
    reason: str


@dataclass(frozen=True)
class DiffReport:
    """Categorized comparison of model vs current."""

    gaps: tuple[SlotGap, ...]
    misfits: tuple[Misfit, ...]
    overlaps: tuple[Overlap, ...]
    holding_fits: tuple[HoldingFit, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "gaps": [g.to_dict() for g in self.gaps],
            "misfits": [m.to_dict() for m in self.misfits],
            "overlaps": [o.to_dict() for o in self.overlaps],
            "holding_fits": [
                {"ticker": h.ticker, "slot_kind": h.slot_kind, "reason": h.reason}
                for h in self.holding_fits
            ],
        }


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_holding(
    holding: dict[str, Any],
    *,
    slots: tuple[Slot, ...],
    excluded_sectors: set[str] | None = None,
) -> tuple[str | None, str]:
    """Return ``(slot_kind, reason)`` for a single holding.

    Mapping rules (first match wins):
      1. Ticker is a canonical broad-market ETF (BROAD_CORE_TICKERS) → broad_core.
      2. Ticker is a canonical defensive ETF (DEFENSIVE_ETFS) → defensive
         (only if the spec has a defensive slot).
      3. Holding is an ETF whose sector matches a spec sector_growth hint,
         either via ``tickers.sector`` or via the canonical ``SECTOR_ETF_MAP`` —
         the latter catches SPDR sector ETFs whose `sector` column is null.
      4. Holding is an ETF in a defensive sector with a defensive slot present
         → defensive. Stocks NEVER land in the defensive slot via this rule:
         a single name in the Utilities/Staples sector isn't defensive in the
         portfolio-construction sense — only low-vol / dividend ETFs are.
      5. Holding is a stock with large/mega market cap → individual_core
         (only if the spec has an individual_core slot).
      6. Holding is a stock with mid/small cap → individual_upside
         (only if the spec has an individual_upside slot).
      7. Otherwise → misfit, with reason explaining why.

    Excluded sectors short-circuit to misfit even if otherwise classifiable.
    """
    from ..constants import SECTOR_ETF_MAP

    ticker = str(holding.get("ticker") or "").upper()
    is_etf = bool(holding.get("is_etf"))
    sector = str(holding.get("sector") or "")
    bucket = str(holding.get("market_cap_bucket") or "").lower()
    excluded_sectors = excluded_sectors or set()

    slot_kinds = {s.kind for s in slots}
    sector_hints_by_sector = {
        (s.sector_hint or ""): s.sector_hint
        for s in slots if s.kind == "sector_growth" and s.sector_hint
    }
    sector_hints_lower = {k.strip().lower(): k for k in sector_hints_by_sector if k}
    # Canonical SPDR ticker → sector name, restricted to hints we actually have.
    canonical_ticker_to_sector = {
        SECTOR_ETF_MAP[sec].upper(): sec
        for sec in sector_hints_by_sector
        if sec in SECTOR_ETF_MAP
    }

    if sector and sector in excluded_sectors:
        return None, f"sector '{sector}' is in user-excluded constraints"

    if ticker in BROAD_CORE_TICKERS:
        if "broad_core" in slot_kinds:
            return "broad_core", "canonical broad-market ETF"
        return None, "broad ETF held but no broad_core slot in composition"

    if ticker in DEFENSIVE_ETFS and "defensive" in slot_kinds:
        return "defensive", "canonical defensive ETF"

    if is_etf:
        if sector and sector.lower() in sector_hints_lower:
            return "sector_growth", f"ETF aligned with sector hint '{sector}'"
        if ticker in canonical_ticker_to_sector:
            return "sector_growth", f"canonical SPDR ETF for {canonical_ticker_to_sector[ticker]}"
        if sector in DEFENSIVE_SECTORS and "defensive" in slot_kinds:
            return "defensive", f"defensive-sector ETF ({sector})"

    if not is_etf and bucket in {"mega", "large"} and "individual_core" in slot_kinds:
        return "individual_core", f"{bucket}-cap stock"

    if not is_etf and bucket in {"mid", "small", "micro"} and "individual_upside" in slot_kinds:
        return "individual_upside", f"{bucket}-cap stock (upside slot)"

    if is_etf and "sector_growth" in slot_kinds:
        return "sector_growth", "ETF without sector hint match — assigned to sector_growth"

    return None, "no matching slot in composition"


def diff_portfolio(
    model: ModelPortfolio,
    holdings: list[dict[str, Any]],
    *,
    excluded_sectors: set[str] | None = None,
) -> DiffReport:
    """Compare ``model`` against ``holdings`` and produce a DiffReport.

    ``holdings`` is a list of dicts with at minimum ``ticker``, ``current_weight_pct``,
    ``is_etf``, ``sector``, ``market_cap_bucket``. Optionally ``composite_zscore``.
    """
    slot_target_by_kind: dict[str, float] = {}
    slot_picks_by_kind: dict[str, list[str]] = {}
    # Sum target weight per kind (sector_growth has multiple per-sector slots)
    for fs in model.filled_slots:
        slot_target_by_kind[fs.slot.kind] = slot_target_by_kind.get(fs.slot.kind, 0.0) + fs.slot.target_weight_pct
        slot_picks_by_kind.setdefault(fs.slot.kind, []).extend(p.ticker for p in fs.picks)

    by_slot_held_weight: dict[str, float] = {}
    by_slot_held_tickers: dict[str, list[str]] = {}
    misfits: list[Misfit] = []
    overlaps: list[Overlap] = []
    holding_fits: list[HoldingFit] = []

    slots_tuple = tuple(fs.slot for fs in model.filled_slots)

    for h in holdings:
        ticker = h["ticker"]
        weight = float(h.get("current_weight_pct") or 0.0)
        z = h.get("composite_zscore")
        slot_kind, reason = classify_holding(h, slots=slots_tuple, excluded_sectors=excluded_sectors)
        holding_fits.append(HoldingFit(ticker=ticker, slot_kind=slot_kind, reason=reason))
        if slot_kind is None:
            misfits.append(Misfit(
                ticker=ticker,
                current_weight_pct=weight,
                reason=reason,
                composite_zscore=float(z) if z is not None else None,
            ))
            continue
        target_for_kind = slot_target_by_kind.get(slot_kind, 0.0)
        overlaps.append(Overlap(
            ticker=ticker,
            slot_kind=slot_kind,
            current_weight_pct=weight,
            slot_target_weight_pct=target_for_kind,
            composite_zscore=float(z) if z is not None else None,
        ))
        by_slot_held_weight[slot_kind] = by_slot_held_weight.get(slot_kind, 0.0) + weight
        by_slot_held_tickers.setdefault(slot_kind, []).append(ticker)

    gaps: list[SlotGap] = []
    for kind, target in slot_target_by_kind.items():
        if kind == "cash":
            continue
        current = by_slot_held_weight.get(kind, 0.0)
        if target <= 0:
            continue
        # Gap when current is materially below target.
        if current < target * UNDERFILL_RATIO:
            shortfall = target - current
            # Use the first slot of this kind as the representative for the gap.
            repr_slot = next(
                (fs.slot for fs in model.filled_slots if fs.slot.kind == kind),
                None,
            )
            if repr_slot is None:
                continue
            gaps.append(SlotGap(
                slot=repr_slot,
                target_weight_pct=target,
                current_weight_pct=current,
                shortfall_pct=shortfall,
                recommended_picks=tuple(slot_picks_by_kind.get(kind, [])),
                held_in_slot=tuple(by_slot_held_tickers.get(kind, [])),
            ))

    return DiffReport(
        gaps=tuple(gaps),
        misfits=tuple(misfits),
        overlaps=tuple(overlaps),
        holding_fits=tuple(holding_fits),
    )
