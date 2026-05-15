"""Insert/upsert Roth IRA positions for the configured app user.

cost_basis and target_weight_pct are left NULL for now — drift detection and
P&L need those, but the rest of the system works without them.
"""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from portfolio_intel.config import get_settings
from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import positions as position_repo

POSITIONS = [
    ("ASTS", Decimal("9")),
    ("DKNG", Decimal("35")),
    ("IONQ", Decimal("13")),
    ("OKLO", Decimal("17")),
    ("PLTR", Decimal("9")),
    ("RKLB", Decimal("14")),
    ("SMH", Decimal("4")),
    ("VTI", Decimal("10")),
]

# ETFs aren't in SEC company_tickers.json — seed them if missing.
ETFS_TO_ENSURE = [
    ("SMH", "VanEck Semiconductor ETF"),
    ("VTI", "Vanguard Total Stock Market ETF"),
]


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set in .env")
    user_id = UUID(s.app_user_id)

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, name FROM accounts WHERE user_id = %s AND account_type = 'roth_ira' ORDER BY created_at LIMIT 1",
            (str(user_id),),
        )
        row = cur.fetchone()
    if not row:
        raise SystemExit(f"No Roth IRA account for user {user_id} — run bootstrap.py first")
    account_id = row["id"] if isinstance(row["id"], UUID) else UUID(row["id"])
    print(f"Account: {row['name']} ({account_id})")

    with get_db() as conn, conn.cursor() as cur:
        for ticker, name in ETFS_TO_ENSURE:
            cur.execute(
                """
                INSERT INTO tickers (ticker, name, is_etf, in_universe)
                VALUES (%s, %s, TRUE, TRUE)
                ON CONFLICT (ticker) DO NOTHING
                """,
                (ticker, name),
            )

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT ticker FROM tickers WHERE ticker = ANY(%s)",
            ([t for t, _ in POSITIONS],),
        )
        present = {r["ticker"] for r in cur.fetchall()}
    missing = [t for t, _ in POSITIONS if t not in present]
    if missing:
        print(f"ERROR: tickers still missing after ETF seed: {missing}")
        return

    for ticker, shares in POSITIONS:
        position_repo.upsert_position(account_id=account_id, ticker=ticker, shares=shares)
        print(f"  upserted {ticker}: {shares} shares")

    print(f"\nDone. {len(POSITIONS)} positions in account {account_id}.")


if __name__ == "__main__":
    main()
