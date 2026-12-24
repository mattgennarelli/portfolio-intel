"""Write theses for the demo holdings with the real pipeline. THIS CALLS THE PAID API.

    DEMO_DATABASE_URL=postgresql://... python scripts/demo_theses.py

Run after demo_seed.py and before demo_export.py. Reads ANTHROPIC_API_KEY, and
FINNHUB_API_KEY for headlines if present, from the environment or the repo .env.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta

from demo_common import DEMO_ACCOUNT_ID, DEMO_USER_ID, configure

configure(keep_from_env_file=("ANTHROPIC_API_KEY", "FINNHUB_API_KEY", "EDGAR_USER_AGENT"))
os.environ["DAILY_LLM_COST_HARD_LIMIT_USD"] = "2"

from portfolio_intel.data.edgar_client import EdgarClient
from portfolio_intel.db.repositories import positions as position_repo
from portfolio_intel.db.repositories import tickers as ticker_repo
from portfolio_intel.llm import cost_tracker
from portfolio_intel.portfolio.snapshot import account_snapshot
from portfolio_intel.theses.generate import generate_thesis
from portfolio_intel.theses.weight_check import weight_errors


def check_sec_access(tickers: list[str]) -> None:
    """Before any paid call: every stock must get filings back from SEC.

    Funds are skipped: they file none of the forms the thesis reads.
    """
    if "@" not in os.environ["EDGAR_USER_AGENT"]:
        sys.exit('Set EDGAR_USER_AGENT in .env to "portfolio-intel you@yourdomain" (SEC requires a contact).')
    since = date.today() - timedelta(days=180)
    missing = [
        t for t in tickers
        if not ticker_repo.get_ticker(t)["is_etf"] and not EdgarClient().get_recent_filings(t, since=since)
    ]
    if missing:
        sys.exit(f"SEC returned no filings for {', '.join(missing)}; not spending anything.")


def main() -> None:
    tickers = [p["ticker"] for p in position_repo.list_for_account(DEMO_ACCOUNT_ID)]
    check_sec_access(tickers)
    for ticker in tickers:
        thesis = generate_thesis(user_id=DEMO_USER_ID, account_id=DEMO_ACCOUNT_ID, ticker=ticker)
        print(f"{ticker}: written (spent today ${cost_tracker.todays_total_usd():.3f})")
        weights = next(p for p in account_snapshot(DEMO_ACCOUNT_ID)["positions"] if p["ticker"] == ticker)
        for error in weight_errors(
            thesis,
            current=weights["current_weight_pct"],
            target=weights["target_weight_pct"],
            cap=25.0,
        ):
            print(f"  WEIGHT MISMATCH {ticker} {error}")


if __name__ == "__main__":
    main()
