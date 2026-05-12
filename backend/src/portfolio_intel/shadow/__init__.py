"""Shadow-mode validation: backfill historical recommendations and validate forward-return alpha."""

from .backfill import backfill_history
from .validate import validate_runs

__all__ = ["backfill_history", "validate_runs"]
