"""Normalization pipeline: winsorize → sign-flip lower-is-better → sector z-score."""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

import numpy as np

from ..utils.math import winsorize, zscore

log = logging.getLogger(__name__)

# Minimum bucket size for sector-relative z-scoring. Sectors with fewer
# tickers (and the None bucket) fold into a single global cross-section so
# the z-scores stay informative when sector coverage is sparse.
MIN_SECTOR_SIZE = 20

# Per (bucket, feature) we need at least this many valid (non-NaN) values
# before z-scoring is meaningful. Below this threshold the feature is
# dropped — zscore() returns 0 for a single-valid-point bucket, which
# produces misleading "I am at the mean" composites when really there is
# no cross-section to compare against.
MIN_VALID_VALUES = 2

# Sub-factors where LOWER raw value is more attractive — we flip sign so all features
# end up with "higher z-score = more attractive."
LOWER_IS_BETTER: set[str] = {
    "pe_ttm",
    "ps_ttm",
    "pb",
    "ev_ebitda",
    "debt_to_equity",
    "short_interest_trend",
    "distance_52w_high",  # closer to high (less negative) is better; sign already aligns
}


def normalize_subfactors(
    universe_features: dict[str, dict[str, float | None]],
    ticker_to_sector: dict[str, str | None],
) -> dict[str, dict[str, float]]:
    """Sector-bucketed winsorize + z-score → returns per-ticker normalized z-scores.

    Input: {ticker: {feature_name: raw_value, ...}}
    Output: {ticker: {feature_name: zscore, ...}} — only for features computed
    """
    sector_buckets: dict[str | None, list[str]] = defaultdict(list)
    for t in universe_features:
        sector_buckets[ticker_to_sector.get(t)].append(t)

    # Fold the None bucket and any undersized sector into a global fallback
    # so thin-coverage sectors still get useful cross-sectional z-scores.
    global_bucket = sector_buckets.pop(None, [])
    for sector in list(sector_buckets.keys()):
        if len(sector_buckets[sector]) < MIN_SECTOR_SIZE:
            global_bucket.extend(sector_buckets.pop(sector))
    if global_bucket:
        sector_buckets["__global__"] = global_bucket

    normalized: dict[str, dict[str, float]] = {t: {} for t in universe_features}

    feature_names = sorted({f for feats in universe_features.values() for f in feats.keys()})

    for sector, tickers in sector_buckets.items():
        for fname in feature_names:
            raw = [universe_features[t].get(fname) for t in tickers]
            arr = np.asarray(
                [v if v is not None else np.nan for v in raw],
                dtype=float,
            )
            if (~np.isnan(arr)).sum() < MIN_VALID_VALUES:
                continue
            winz = winsorize(arr.tolist(), 0.01, 0.99)
            zs = zscore(winz.tolist())
            if fname in LOWER_IS_BETTER:
                zs = -zs
            for t, z in zip(tickers, zs):
                if not np.isnan(z):
                    normalized[t][fname] = float(z)

    return normalized
