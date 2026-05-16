"""Action trigger gate.

The action layer reads the diff report (composition vs holdings) and the
regime snapshot and decides what — if anything — to surface to the user.

A trade fires only when one of the named triggers is hit. Sells do not need to
be paired with buys; buys do not need to be paired with sells. Magnitude scales
with the trigger.

Triggers (in priority order):
  1. ``thesis_collapse``       — held position composite z <= THESIS_COLLAPSE_Z
  2. ``misfit_disposal``       — holding doesn't map to any slot in the model
  3. ``sector_downturn``       — held position in bottom-bucket regime sector with weak z
  4. ``regime_shift``          — defensive regime + risk-heavy portfolio
  5. ``composition_overweight`` — slot current > target * OVERWEIGHT_RATIO
  6. ``cash_deployment``       — cash > target_cash + CASH_OVERFLOW_PCT and a gap exists
  7. ``slot_gap``              — slot under-filled and no specific overflow
"""

from .service import AdvisorView, build_advisor_view
from .state import dedupe_key, merge_proposals
from .types import (
    Action,
    ActionKind,
    Trigger,
    propose_actions,
)

__all__ = [
    "Action",
    "ActionKind",
    "AdvisorView",
    "Trigger",
    "build_advisor_view",
    "dedupe_key",
    "merge_proposals",
    "propose_actions",
]
