"""Entrypoints for console scripts declared in pyproject.toml."""

from __future__ import annotations

import sys


def seed_universe() -> None:
    from .data.universe import UniverseClient
    client = UniverseClient()
    n = client.seed_universe(max_tickers=3000)
    print(f"Seeded {n} tickers")


def backfill_prices() -> None:
    import time
    from datetime import date, timedelta
    import pandas as pd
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
    max_tickers_arg = next((a.split("=", 1)[1] for a in args if a.startswith("--max-tickers=")), None)
    max_tickers = int(max_tickers_arg) if max_tickers_arg else None
    universe = ticker_repo.list_universe()
    from .db.client import get_db
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT DISTINCT ticker FROM prices_daily")
        already_done = {r["ticker"] for r in cur.fetchall()}
    remaining = [r for r in universe if r["ticker"] not in already_done]
    if max_tickers:
        remaining = remaining[:max_tickers]
    print(
        f"Backfilling {len(remaining)} tickers since {since} "
        f"(skipping {len(already_done)} already in prices_daily)",
        flush=True,
    )
    for chunk_start in range(0, len(remaining), 5):
        batch = [r["ticker"] for r in remaining[chunk_start : chunk_start + 5]]
        print(f"  fetching {chunk_start + 1}-{chunk_start + len(batch)}/{len(remaining)}...", flush=True)
        histories = yf.batch_history(batch, since=since)
        for ticker, df in histories.items():
            if df is None or df.empty:
                continue
            with get_db() as conn:
                with conn.cursor() as cur:
                    for d, row in df.iterrows():
                        close = _f(row.get("close"))
                        if close is None:
                            continue  # skip rows yfinance returned as NaN (pre-IPO or failed fetch)
                        vol = row.get("volume")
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
                                close,
                                _f(row.get("adj_close")),
                                0 if vol is None or pd.isna(vol) else int(vol),
                            ),
                        )
        print(f"  done {chunk_start + len(batch)}/{len(remaining)}", flush=True)
        time.sleep(2)


def enrich_universe() -> None:
    """Augment tickers rows with sector/industry/market_cap from yfinance.get_info.

    Skips tickers already enriched (non-null sector). Use --max-tickers=N to cap.
    """
    import time
    from .data.universe import UniverseClient
    from .db.client import get_db
    from .db.repositories import tickers as ticker_repo

    client = UniverseClient()
    args = sys.argv[1:]
    max_tickers_arg = next(
        (a.split("=", 1)[1] for a in args if a.startswith("--max-tickers=")), None
    )
    max_tickers = int(max_tickers_arg) if max_tickers_arg else 50

    universe = ticker_repo.list_universe()
    todo = [r for r in universe if not r.get("sector") and not r.get("is_etf")][:max_tickers]
    print(f"Enriching {len(todo)} tickers", flush=True)
    for i, row in enumerate(todo, 1):
        ticker = row["ticker"]
        try:
            info = client._yf.get_info(ticker)
        except Exception as exc:  # noqa: BLE001
            print(f"  [{i}/{len(todo)}] {ticker}: FAIL {exc!r}", flush=True)
            continue
        with get_db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE tickers SET
                    name = COALESCE(%s, name),
                    sector = %s,
                    industry = %s,
                    market_cap_value = %s,
                    last_refreshed_at = now()
                WHERE ticker = %s
                """,
                (
                    info.get("name"),
                    info.get("sector"),
                    info.get("industry"),
                    info.get("market_cap_value"),
                    ticker,
                ),
            )
        if i % 10 == 0 or i == len(todo):
            print(f"  [{i}/{len(todo)}] {ticker} ok", flush=True)
        time.sleep(0.4)


def backfill_fundamentals() -> None:
    """Snapshot latest fundamentals (yfinance) into the fundamentals table.

    One yfinance Ticker.info call per ticker — rate-limited, expect throttling.
    Run alongside `caffeinate -i` and wrap in a `while true; sleep 30; done`
    loop so the OS can reclaim resources between batches.
    """
    import json
    import time
    from datetime import date
    from .data.yfinance_client import YFinanceClient
    from .db.client import get_db
    from .db.repositories import tickers as ticker_repo

    yf = YFinanceClient()
    args = sys.argv[1:]
    max_tickers_arg = next(
        (a.split("=", 1)[1] for a in args if a.startswith("--max-tickers=")), None
    )
    max_tickers = int(max_tickers_arg) if max_tickers_arg else None
    refresh = "--refresh" in args
    etfs_only = "--etfs-only" in args
    fiscal_year = date.today().year

    universe = ticker_repo.list_universe()
    if etfs_only:
        universe = [r for r in universe if r.get("is_etf")]
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT ticker FROM fundamentals "
            "WHERE fiscal_period = 'ttm' AND fiscal_year = %s",
            (fiscal_year,),
        )
        already_done = {r["ticker"] for r in cur.fetchall()}
    remaining = (
        [r for r in universe if r["ticker"] not in already_done]
        if not refresh else list(universe)
    )
    if max_tickers:
        remaining = remaining[:max_tickers]
    print(
        f"Fundamentals backfill: {len(remaining)} tickers "
        f"(skipping {len(already_done)} already snapshot for FY{fiscal_year})",
        flush=True,
    )
    for i, row in enumerate(remaining, 1):
        ticker = row["ticker"]
        is_etf = bool(row.get("is_etf"))
        try:
            data = yf.get_etf_fundamentals(ticker) if is_etf else yf.get_fundamentals(ticker)
        except Exception as exc:  # noqa: BLE001
            print(f"  [{i}/{len(remaining)}] {ticker}: FAIL {exc!r}", flush=True)
            time.sleep(1)
            continue
        if not any(v is not None for k, v in data.items() if k != "fetched_at"):
            print(f"  [{i}/{len(remaining)}] {ticker}: empty payload, skipping", flush=True)
            continue
        with get_db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO fundamentals
                  (ticker, fiscal_period, fiscal_year, reported_at, data, source)
                VALUES (%s, 'ttm', %s, now(), %s, 'yfinance')
                ON CONFLICT (ticker, fiscal_period, fiscal_year)
                DO UPDATE SET data = EXCLUDED.data, reported_at = EXCLUDED.reported_at
                """,
                (ticker, fiscal_year, json.dumps(data)),
            )
        if i % 25 == 0 or i == len(remaining):
            print(f"  [{i}/{len(remaining)}] {ticker} ok", flush=True)
        time.sleep(0.4)


def snapshot_analyst() -> None:
    """Daily snapshot of analyst-consensus fields (PT, forward EPS) from yfinance.

    Idempotent per (ticker, date). Builds the history needed for 90d deltas
    in factors/sentiment.py. Run nightly via cron.

    Flags:
      --max-tickers=N : cap for smoke tests
      --etfs-only     : snapshot only ETFs
    """
    import time
    from datetime import date
    from .data.yfinance_client import YFinanceClient
    from .db.repositories import analyst as analyst_repo
    from .db.repositories import tickers as ticker_repo

    yf = YFinanceClient()
    args = sys.argv[1:]
    max_tickers_arg = next(
        (a.split("=", 1)[1] for a in args if a.startswith("--max-tickers=")), None
    )
    max_tickers = int(max_tickers_arg) if max_tickers_arg else None
    etfs_only = "--etfs-only" in args

    universe = ticker_repo.list_universe()
    if etfs_only:
        universe = [r for r in universe if r.get("is_etf")]
    if max_tickers:
        universe = universe[:max_tickers]

    today = date.today()
    print(f"Analyst snapshot: {len(universe)} tickers for {today}", flush=True)
    ok = 0
    for i, row in enumerate(universe, 1):
        ticker = row["ticker"]
        try:
            data = yf.get_analyst_snapshot(ticker)
        except Exception as exc:  # noqa: BLE001
            print(f"  [{i}/{len(universe)}] {ticker}: FAIL {exc!r}", flush=True)
            time.sleep(0.5)
            continue
        if not any(v is not None for v in data.values()):
            continue  # no analyst coverage — don't pollute the table
        analyst_repo.upsert_snapshot(ticker, today, data)
        ok += 1
        if i % 100 == 0 or i == len(universe):
            print(f"  [{i}/{len(universe)}] {ticker} ok ({ok} with coverage)", flush=True)
        time.sleep(0.3)
    print(f"Snapshot complete: {ok}/{len(universe)} had analyst coverage", flush=True)


def run_shadow_validation() -> None:
    from .jobs.shadow_backfill import main as shadow_main
    shadow_main()


def score_etfs_cmd() -> None:
    """Score all ETFs in the universe as a single cohort."""
    from .db.repositories import tickers as ticker_repo
    from .factors.etf import score_etfs

    args = sys.argv[1:]
    offline = "--offline" in args
    rows = ticker_repo.list_universe()
    etfs = [r["ticker"] for r in rows if r.get("is_etf")]
    print(f"Scoring {len(etfs)} ETFs (offline={offline})", flush=True)
    if not etfs:
        return
    result = score_etfs(etfs, offline=offline)
    scored = sum(1 for r in result.values() if r.get("composite_zscore") is not None)
    print(f"Scored {scored}/{len(etfs)} ETFs", flush=True)


def score_universe_cmd() -> None:
    """Score all non-ETF tickers in the universe with sector-bucketed z-scores.

    Flags:
      --offline       : skip yfinance fallback (use DB only)
      --max-tickers=N : cap for smoke tests
      --batch=N       : chunk size for progress prints (default 100)
    """
    from .db.repositories import tickers as ticker_repo
    from .factors.score import score_universe

    args = sys.argv[1:]
    offline = "--offline" in args
    max_tickers_arg = next((a.split("=", 1)[1] for a in args if a.startswith("--max-tickers=")), None)
    max_tickers = int(max_tickers_arg) if max_tickers_arg else None
    batch_arg = next((a.split("=", 1)[1] for a in args if a.startswith("--batch=")), None)
    batch = int(batch_arg) if batch_arg else 100

    rows = ticker_repo.list_universe()
    stocks = [r["ticker"] for r in rows if not r.get("is_etf")]
    if max_tickers:
        stocks = stocks[:max_tickers]
    total = len(stocks)
    print(f"Scoring {total} stocks (offline={offline}, batch={batch})", flush=True)
    if not stocks:
        return

    scored_total = 0
    for i in range(0, total, batch):
        chunk = stocks[i : i + batch]
        result = score_universe(chunk, offline=offline)
        scored_total += sum(1 for r in result.values() if r.get("composite_zscore") is not None)
        print(f"  [{i + len(chunk)}/{total}] cumulative scored={scored_total}", flush=True)
    print(f"Scored {scored_total}/{total} stocks", flush=True)


def _f(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    import math
    if math.isnan(f):
        return None
    return f
