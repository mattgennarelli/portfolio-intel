"""Write theses for the demo holdings with the real pipeline. THIS CALLS THE PAID API.

    DEMO_DATABASE_URL=postgresql://... python scripts/demo_theses.py

Run after demo_seed.py and before demo_export.py. Reads ANTHROPIC_API_KEY, and
FINNHUB_API_KEY for headlines if present, from the environment or the repo .env.
"""

from __future__ import annotations

import os

from demo_common import DEMO_ACCOUNT_ID, DEMO_USER_ID, configure

configure(keep_from_env_file=("ANTHROPIC_API_KEY", "FINNHUB_API_KEY"))
os.environ["DAILY_LLM_COST_HARD_LIMIT_USD"] = "2"

from portfolio_intel.db.repositories import positions as position_repo
from portfolio_intel.llm import cost_tracker
from portfolio_intel.theses.generate import generate_thesis


def main() -> None:
    for position in position_repo.list_for_account(DEMO_ACCOUNT_ID):
        ticker = position["ticker"]
        generate_thesis(user_id=DEMO_USER_ID, account_id=DEMO_ACCOUNT_ID, ticker=ticker)
        print(f"{ticker}: written (spent today ${cost_tracker.todays_total_usd():.3f})")


if __name__ == "__main__":
    main()
