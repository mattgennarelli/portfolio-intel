"""Augment universe tickers with sector/industry/market cap from yfinance.

Usage:
    python -u scripts/enrich_universe.py [--max-tickers=N]   # default 50
"""

from __future__ import annotations

from portfolio_intel.scripts_entry import enrich_universe

if __name__ == "__main__":
    enrich_universe()
