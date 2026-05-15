"""Backfill fundamentals snapshot for the universe via yfinance.

Usage:
    python -u scripts/backfill_fundamentals.py [--max-tickers=N] [--refresh]

Resume is automatic — already-snapshot tickers for the current fiscal year are skipped.
Pass `--refresh` to force a refetch (overwrites latest snapshot via UPSERT).
"""

from __future__ import annotations

from portfolio_intel.scripts_entry import backfill_fundamentals

if __name__ == "__main__":
    backfill_fundamentals()
