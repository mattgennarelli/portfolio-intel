"""Diff engine: compare a model portfolio against current holdings.

Outputs three categorized lists:

  - **Gaps**: composition slots whose current realized weight is materially
    below target. Drives BUY actions.
  - **Misfits**: held tickers that don't belong to any slot. Drives SELL or
    "reposition" actions.
  - **Overlaps**: held tickers that align with a slot — the kept core.

The action layer (layer 6) reads this report and decides what (if anything)
to surface to the user.
"""

from .engine import (
    DiffReport,
    HoldingFit,
    SlotGap,
    Misfit,
    Overlap,
    classify_holding,
    diff_portfolio,
)

__all__ = [
    "DiffReport",
    "HoldingFit",
    "Misfit",
    "Overlap",
    "SlotGap",
    "classify_holding",
    "diff_portfolio",
]
