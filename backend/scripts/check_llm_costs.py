"""Print the 5 most recent llm_costs rows."""

from __future__ import annotations

from portfolio_intel.db.client import get_db


def main() -> None:
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT purpose, model, input_tokens, output_tokens, "
            "cost_usd, latency_ms, occurred_at "
            "FROM llm_costs ORDER BY occurred_at DESC LIMIT 5"
        )
        for r in cur.fetchall():
            print(r)


if __name__ == "__main__":
    main()
