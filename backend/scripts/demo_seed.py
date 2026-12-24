#!/usr/bin/env python3
"""Build the public demo dataset: a fictional portfolio on real market data.

    DEMO_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/demo \
        python scripts/demo_seed.py

Wipes the target database, applies every migration, pulls prices and
fundamentals from Yahoo Finance, then runs the same scoring code the nightly job
runs. Makes no LLM calls. Follow with ``scripts/demo_export.py``.
"""

from __future__ import annotations

import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import demo_common

demo_common.configure()

from fastapi.testclient import TestClient

from portfolio_intel import scripts_entry
from portfolio_intel.api.main import app
from portfolio_intel.data.yfinance_client import YFinanceClient
from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import events as event_repo
from portfolio_intel.db.repositories import tickers as ticker_repo
from portfolio_intel.db.repositories import user_profiles as profile_repo
from portfolio_intel.events import price_volume
from portfolio_intel.factors.score import apply_held_overlay, score_universe

MIGRATIONS = Path(__file__).resolve().parent.parent / "src/portfolio_intel/db/migrations"

# A small, well-known universe. Technology is deliberately at least 20 names so
# the engine's sector-relative z-scoring applies to it (MIN_SECTOR_SIZE).
STOCKS = ["AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "CRM", "ADBE", "AMD", "CSCO", "ACN", "IBM", "INTC", "QCOM", "TXN", "NOW", "INTU", "AMAT", "MU", "PANW", "ANET", "JNJ", "LLY", "UNH", "MRK", "ABBV", "PFE", "TMO", "ISRG", "JPM", "BAC", "GS", "V", "MA", "BLK", "AXP", "SCHW", "AMZN", "TSLA", "HD", "MCD", "NKE", "LOW", "BKNG", "COST", "PG", "KO", "PEP", "WMT", "GOOGL", "META", "NFLX", "DIS", "TMUS", "CAT", "HON", "UNP", "GE", "RTX", "DE", "UPS", "LMT", "XOM", "CVX", "COP", "SLB", "NEE", "DUK", "LIN", "FCX", "PLD", "AMT"]
# Mid caps, so the upside slot (mid and smaller) has candidates.
MID_CAPS = ["LNTH", "CROX", "BOOT", "ETSY", "THO", "QLYS", "TENB", "HAE", "PII", "AAON"]
STOCKS += MID_CAPS

ETFS = ["SPY", "VOO", "QQQ", "XLK", "XLF", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE", "XLC", "SCHD", "VYM"]

# The fictional portfolio: (ticker, shares, days before today the lot was bought).
BUYS = [
    ("VOO", 40, 400),
    ("AAPL", 45, 380),
    ("MSFT", 25, 330),
    ("JPM", 30, 300),
    ("JNJ", 35, 270),
    ("COST", 8, 240),
    ("XOM", 60, 200),
    ("NVDA", 90, 160),
]
SELLS = [("XOM", 15, 60)]
CASH_LEFT = 4_000

PROFILE = {
    "risk_tolerance": 6,
    "time_horizon": "long",
    "cash_floor_pct": 4.0,
    "broad_anchor_pct": 30.0,
    "defensive_floor_pct": 5.0,
    "max_single_position_pct": 25.0,
    "max_sector_pct": 40.0,
    "max_industry_pct": 30.0,
    "themes": {"ai/tech": 1.0},
    "constraints": [],
}


def reset_database() -> None:
    with get_db() as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    for path in sorted(MIGRATIONS.glob("*.sql")):
        with get_db() as conn:
            conn.execute(path.read_text())
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (id, email, display_name) VALUES (%s, 'demo@example.com', 'Demo')",
            (str(demo_common.DEMO_USER_ID),),
        )
        conn.execute(
            "INSERT INTO accounts (id, user_id, name, account_type) "
            "VALUES (%s, %s, 'Demo brokerage', 'taxable_brokerage')",
            (str(demo_common.DEMO_ACCOUNT_ID), str(demo_common.DEMO_USER_ID)),
        )


def load_tickers() -> None:
    yf = YFinanceClient()
    for ticker in STOCKS + ETFS:
        info = yf.get_info(ticker)
        if not info.get("name"):
            sys.exit(f"No Yahoo metadata for {ticker}; rerun once rate limits clear.")
        is_etf = ticker in ETFS
        ticker_repo.upsert_ticker(
            ticker,
            name=info["name"],
            sector=None if is_etf else info.get("sector"),
            industry=None if is_etf else info.get("industry"),
            market_cap_value=None if is_etf else info.get("market_cap_value"),
            is_etf=is_etf,
        )
        time.sleep(0.3)


def run_entry(command, *args: str) -> None:
    """Call one of the package's console-script functions with its own argv."""
    saved, sys.argv = sys.argv, [command.__name__, *args]
    try:
        command()
    finally:
        sys.argv = saved


def check_coverage() -> None:
    """Fail loudly instead of publishing a half-empty snapshot."""
    want = len(STOCKS) + len(ETFS)
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(DISTINCT ticker) AS n FROM prices_daily")
        priced = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(DISTINCT ticker) AS n FROM fundamentals")
        fundamentals = cur.fetchone()["n"]
    print(f"Coverage: {priced}/{want} priced, {fundamentals}/{want} with fundamentals")
    if priced < want or fundamentals < want * 0.95:
        sys.exit("Coverage too low; rerun once Yahoo rate limits clear.")
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM tickers WHERE NOT is_etf AND market_cap_bucket IN ('mid','small','micro')")
        smaller = cur.fetchone()["n"]
    if smaller < 6:
        sys.exit(f"Only {smaller} mid or small caps; the upside slot needs candidates.")


def close_on_or_before(ticker: str, day: date) -> float:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT close FROM prices_daily WHERE ticker = %s AND date <= %s ORDER BY date DESC LIMIT 1",
            (ticker, day),
        )
        row = cur.fetchone()
    if not row:
        sys.exit(f"No price for {ticker} on or before {day}")
    return round(float(row["close"]), 2)


def build_portfolio() -> None:
    """Record the trades through the real ledger API, which maintains positions."""
    today = date.today()
    trades = [("buy", t, n, today - timedelta(days=ago)) for t, n, ago in BUYS]
    trades += [("sell", t, n, today - timedelta(days=ago)) for t, n, ago in SELLS]
    trades = [(kind, t, n, day, close_on_or_before(t, day)) for kind, t, n, day in trades]
    spent = sum(n * price * (1 if kind == "buy" else -1) for kind, _, n, _, price in trades)

    client = TestClient(app, headers={"Authorization": "Bearer dev"})
    account = str(demo_common.DEMO_ACCOUNT_ID)
    first_day = min(day for *_, day, _ in trades)

    def post(body: dict) -> None:
        response = client.post("/transactions", json={"account_id": account, **body})
        response.raise_for_status()

    post({"type": "deposit", "amount": round(spent + CASH_LEFT, 2), "occurred_at": f"{first_day}T09:00:00Z"})
    for kind, ticker, shares, day, price in sorted(trades, key=lambda trade: trade[3]):
        post({"type": kind, "ticker": ticker, "shares": shares, "price": price, "occurred_at": f"{day}T15:00:00Z"})


def detect_price_events() -> None:
    since = datetime.now() - timedelta(days=90)
    for ticker, *_ in BUYS:
        for event in price_volume.detect(ticker, since=since):
            event_repo.insert_event(ticker=ticker, **event)


def main() -> None:
    reset_database()
    print("Loading ticker metadata...", flush=True)
    load_tickers()
    since = (date.today() - timedelta(days=800)).isoformat()
    run_entry(scripts_entry.backfill_prices, "--since", since)
    run_entry(scripts_entry.backfill_fundamentals)
    run_entry(scripts_entry.snapshot_analyst)
    check_coverage()

    profile_repo.upsert_profile(demo_common.DEMO_USER_ID, PROFILE, reason="demo seed")
    build_portfolio()

    print("Scoring...", flush=True)
    # Same call the factor_scores_recompute job makes: whole universe at once.
    scored = score_universe(STOCKS + ETFS, offline=True)
    have_score = sum(1 for row in scored.values() if row.get("composite_zscore") is not None)
    print(f"Scored {have_score}/{len(scored)}")
    apply_held_overlay(
        user_id=demo_common.DEMO_USER_ID,
        account_id=demo_common.DEMO_ACCOUNT_ID,
        holdings=[t for t, *_ in BUYS],
    )
    detect_price_events()
    print("Seed complete.")


if __name__ == "__main__":
    main()
