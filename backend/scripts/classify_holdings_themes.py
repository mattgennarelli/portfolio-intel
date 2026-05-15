"""Run the LLM theme classifier for current holdings (ADR 011 rev 5).

One-off bootstrap: production fires the classifier lazily on tier-2 promotion
and tier-1 entry. For existing holdings we backfill once here.

Usage:
    python scripts/classify_holdings_themes.py            # cache-aware, skips classified
    python scripts/classify_holdings_themes.py --force    # re-classify all
"""

from __future__ import annotations

import argparse
from uuid import UUID

from portfolio_intel.config import get_settings
from portfolio_intel.db.repositories import positions as position_repo
from portfolio_intel.portfolio.theme_classifier import classify


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set")
    user_id = UUID(s.app_user_id)

    holdings = position_repo.list_for_user(user_id)
    tickers = sorted({p["ticker"] for p in holdings})
    print(f"Classifying {len(tickers)} holdings: {', '.join(tickers)}")

    for ticker in tickers:
        try:
            out = classify(ticker, force=args.force)
            tag = "cache" if out.get("cached") else f"conf={out.get('confidence'):.2f}"
            print(f"  {ticker:<6} [{tag}]  {out['weights']}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {ticker:<6} ERROR: {exc}")


if __name__ == "__main__":
    main()
