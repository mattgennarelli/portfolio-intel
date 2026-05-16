"""Composition framework: produce a target "shape" for a portfolio.

This is the layer above slot-filling: it does not pick tickers, only describes
what mix of broad ETFs / sector ETFs / individual stocks / cash a portfolio
should hold given the user's profile and the current market regime.

The output is a ``CompositionSpec`` — slots + cash allocation. Slot-filling
(see ``portfolio_intel.slotting``) consumes this to surface concrete tickers.
"""

from .framework import (
    CompositionSpec,
    Slot,
    DEFAULT_SLOT_PICKS,
    blank_profile_default,
    compose,
)

__all__ = [
    "CompositionSpec",
    "Slot",
    "DEFAULT_SLOT_PICKS",
    "blank_profile_default",
    "compose",
]
