#!/usr/bin/env python3
"""Freeze the seeded demo database into the JSON the frontend serves in demo mode.

    DEMO_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/demo \
        python scripts/demo_export.py

Every file is the unmodified response of the real API route, so the demo shows
exactly what the backend computes. Prices are the last stored close (the live
intraday overlay is switched off) so all numbers agree with the snapshot date.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import demo_common

demo_common.configure()

from fastapi.testclient import TestClient

from portfolio_intel.actions import service as actions_service
from portfolio_intel.api.main import app
from portfolio_intel.db.client import get_db

OUT = Path(__file__).resolve().parents[2] / "frontend" / "demo-data"
PICK_MODES = ("composite", "upside", "growth", "momentum", "value", "quality")


def write(name: str, payload: object) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n")


def main() -> None:
    actions_service._live_prices = lambda tickers: {}
    client = TestClient(app, headers={"Authorization": "Bearer dev"})

    def get(path: str, *, optional: bool = False):
        response = client.get(path)
        if optional and response.status_code == 404:
            return None
        if response.status_code != 200:
            sys.exit(f"GET {path} -> {response.status_code}: {response.text[:200]}")
        return response.json()

    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT MAX(date) AS d FROM prices_daily")
        as_of = cur.fetchone()["d"]
        cur.execute("SELECT ticker FROM tickers WHERE in_universe ORDER BY ticker")
        universe = [row["ticker"] for row in cur.fetchall()]
    if not universe:
        sys.exit("Empty database; run scripts/demo_seed.py first.")

    shutil.rmtree(OUT, ignore_errors=True)
    account = str(demo_common.DEMO_ACCOUNT_ID)

    write("meta.json", {"as_of": as_of.isoformat(), "universe_size": len(universe)})
    view = get("/advisor/view")
    write("advisor-view.json", view)
    write("portfolio-snapshot.json", get("/portfolio/snapshot"))
    write("transactions.json", get(f"/transactions?account_id={account}&limit=1000"))
    write("profile.json", get("/profile"))
    write("universe.json", get("/universe?limit=500"))
    write("picks-facets.json", get("/advisor/picks/facets"))
    # The full ranking per (mode, exclude_held); sector/cap/asset are plain
    # filters on the same ordering, so the frontend applies them itself.
    write(
        "picks.json",
        {
            f"{mode}:{'unheld' if unheld else 'all'}": get(
                f"/advisor/picks?mode={mode}&exclude_held={str(unheld).lower()}&limit=100"
            )["picks"]
            for mode in PICK_MODES
            for unheld in (True, False)
        },
    )

    theses = 0
    for ticker in universe:
        write(f"drawer/{ticker}.json", get(f"/advisor/thesis/{ticker}"))
        write(f"detail/{ticker}.json", get(f"/universe/{ticker}/detail"))
        current = get(f"/theses/{ticker}", optional=True)
        if current:
            theses += 1
            write(f"theses/{ticker}.json", {"current": current, "history": get(f"/theses/{ticker}/history")})

    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    print(f"Exported {len(universe)} tickers, {theses} theses, {size / 1e6:.1f} MB, as of {as_of}")


if __name__ == "__main__":
    main()
