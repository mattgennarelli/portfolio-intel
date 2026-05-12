"""Event detection: filings, earnings, analyst, price/vol, news, insider, drift, recommendation change."""

from .detect import detect_all_for_ticker

__all__ = ["detect_all_for_ticker"]
