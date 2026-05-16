"""Slot-filling categorizer: pick concrete tickers for each composition slot.

The composition framework decides the *shape* of the portfolio (how much
sector / how much cash / how much upside). Slot-filling decides *which tickers*
fill each slot.

Slot categories:
  - broad_core: VTI/VOO/etc — the broad-market anchor
  - sector_growth: sector ETFs steered by sector_hint
  - individual_core: large/mega-cap stocks with strong composite
  - individual_upside: high-momentum + high-growth speculative names
  - defensive: low-vol / quality / dividend tilt

The categorizer is split:
  - ``rank.py`` is pure: takes a list of scored candidate rows + slot kind and
    returns a ranked sub-list. Unit-tested in isolation.
  - ``service.py`` runs the DB queries and assembles a ``ModelPortfolio``.
"""

from .rank import (
    BROAD_CORE_TICKERS,
    DEFENSIVE_SECTORS,
    SlotPick,
    rank_for_broad_core,
    rank_for_defensive,
    rank_for_individual_core,
    rank_for_individual_upside,
    rank_for_sector_growth,
)
from .service import ModelPortfolio, fill_composition

__all__ = [
    "BROAD_CORE_TICKERS",
    "DEFENSIVE_SECTORS",
    "ModelPortfolio",
    "SlotPick",
    "fill_composition",
    "rank_for_broad_core",
    "rank_for_defensive",
    "rank_for_individual_core",
    "rank_for_individual_upside",
    "rank_for_sector_growth",
]
