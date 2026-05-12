"""Backfill EOD prices for the universe via yfinance."""

from __future__ import annotations

from portfolio_intel.scripts_entry import backfill_prices

if __name__ == "__main__":
    backfill_prices()
