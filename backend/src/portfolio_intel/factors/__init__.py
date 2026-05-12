"""Factor engine — value, quality, growth, momentum, sentiment, technical → composite → bucket."""

from .compute import compute_features_for_ticker
from .recommend import bucket_for_zscore
from .score import score_universe

__all__ = ["compute_features_for_ticker", "bucket_for_zscore", "score_universe"]
