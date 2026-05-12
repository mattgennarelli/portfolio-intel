"""Bootstrap a fresh Supabase Postgres: apply migrations, create default user + Roth account.

Usage:
    DATABASE_URL=postgresql://... python scripts/bootstrap.py --email me@example.com
"""

from __future__ import annotations

import argparse
from pathlib import Path

import psycopg

MIGRATIONS = sorted((Path(__file__).resolve().parent.parent / "src/portfolio_intel/db/migrations").glob("*.sql"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", default="")
    args = parser.parse_args()

    import os
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        raise SystemExit("DATABASE_URL not set")

    with psycopg.connect(db_url, autocommit=True) as conn:
        for m in MIGRATIONS:
            print(f"Applying {m.name}...")
            conn.execute(m.read_text())

        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, display_name) VALUES (%s, %s) ON CONFLICT (email) DO UPDATE SET email = EXCLUDED.email RETURNING id",
                (args.email, args.display_name or args.email.split("@")[0]),
            )
            user_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO accounts (user_id, name, account_type, rebalance_cadence) VALUES (%s, %s, 'roth_ira', 'annual') ON CONFLICT DO NOTHING RETURNING id",
                (user_id, "Roth IRA"),
            )
        print(f"User created: {user_id}")
        print("Default Roth IRA account created.")
        print(f"Set APP_USER_ID={user_id} in your .env")


if __name__ == "__main__":
    main()
