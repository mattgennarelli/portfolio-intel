"""Monte Carlo drawdown simulation (Phase 2 — basic v0 implementation)."""

from __future__ import annotations

from typing import Any

import numpy as np


def simulate(
    *,
    portfolio_returns: list[float],
    horizon_days: int = 252,
    n_paths: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    if not portfolio_returns:
        return {"max_drawdown_p5": None, "max_drawdown_p50": None}
    rs = np.asarray(portfolio_returns, dtype=float)
    rng = np.random.default_rng(seed)
    sampled = rng.choice(rs, size=(n_paths, horizon_days), replace=True)
    paths = np.cumprod(1 + sampled, axis=1)
    cummax = np.maximum.accumulate(paths, axis=1)
    dd = paths / cummax - 1
    max_dd = dd.min(axis=1)
    return {
        "horizon_days": horizon_days,
        "n_paths": n_paths,
        "max_drawdown_p5": float(np.percentile(max_dd, 5)),
        "max_drawdown_p50": float(np.percentile(max_dd, 50)),
        "max_drawdown_p95": float(np.percentile(max_dd, 95)),
    }
