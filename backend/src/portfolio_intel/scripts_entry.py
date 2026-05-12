"""Entrypoints for console scripts declared in pyproject.toml."""

from __future__ import annotations

import sys


def seed_universe() -> None:
    from .data.universe import UniverseClient
    client = UniverseClient()
    n = client.seed_universe(max_tickers=3000)
    print(f"Seeded {n} tickers")


def backfill_prices() -> None:
    from datetime import date, timedelta
    from .data.yfinance_client import YFinanceClient
    from .db.repositories import tickers as ticker_repo

    yf = YFinanceClient()
    args = sys.argv[1:]
    since_arg = next((a.split("=", 1)[1] for a in args if a.startswith("--since=")), None)
    if "--since" in args:
        since_arg = args[args.index("--since") + 1]
    since = (
        date.fromisoformat(since_arg) if since_arg
        else date.today() - timedelta(days=730)
    )
    universe = ticker_repo.list_universe()
    print(f"Backfilling {len(universe)} tickers since {since}")
    for chunk_start in range(0, len(universe), 100):
        batch = [r["ticker"] for r in universe[chunk_start : chunk_start + 100]]
        histories = yf.batch_history(batch, since=since)
        for ticker, df in histories.items():
            if df is None or df.empty:
                continue
            from .db.client import get_db
            with get_db() as conn:
                with conn.cursor() as cur:
                    for d, row in df.iterrows():
                        cur.execute(
                            """
                            INSERT INTO prices_daily (ticker, date, open, high, low, close, adj_close, volume)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (ticker, date) DO NOTHING
                            """,
                            (
                                ticker,
                                d,
                                _f(row.get("open")),
                                _f(row.get("high")),
                                _f(row.get("low")),
                                _f(row.get("close")),
                                _f(row.get("adj_close")),
                                int(row.get("volume") or 0),
                            ),
                        )
        print(f"  done {chunk_start + len(batch)}/{len(universe)}")


def run_shadow_validation() -> None:
    from .jobs.shadow_backfill import main as shadow_main
    shadow_main()


def _f(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
