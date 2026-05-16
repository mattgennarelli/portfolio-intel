"""Market regime context layer.

Computes a deterministic snapshot of the macro environment that other layers
(composition, slotting, action triggers) consume. Inputs are price history of
broad-market and sector ETFs. Outputs are stable bucketed signals — not raw
numbers — because downstream layers reason about regime as a discrete state
(risk-on / neutral / defensive) plus a sector-momentum ranking.

No LLM calls. No external API calls beyond what is already in prices_daily.
Sensible defaults when data is missing so the rest of the stack still works.
"""

from .signals import (
    BROAD_MARKET_TICKER,
    SECTOR_ETFS,
    RegimeSnapshot,
    SectorMomentum,
    classify_regime,
    compute_regime_snapshot,
    default_regime_snapshot,
)

__all__ = [
    "BROAD_MARKET_TICKER",
    "SECTOR_ETFS",
    "RegimeSnapshot",
    "SectorMomentum",
    "classify_regime",
    "compute_regime_snapshot",
    "default_regime_snapshot",
]
