"""Compute factor scores for the user's holdings only.

Single-account (Roth) in v0. Computes target weights and drift via the
portfolio module (ADR 011) and surfaces the held-aware bucket per ticker.

Output is the actionable PM view: target %, current %, drift, recommendation,
and the concrete $ delta + share delta the user would trade to close the gap.
"""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from portfolio_intel.config import get_settings
from portfolio_intel.db.client import get_db
from portfolio_intel.db.repositories import positions as position_repo
from portfolio_intel.factors.score import score_universe


def _latest_close(tickers: list[str]) -> dict[str, float]:
    if not tickers:
        return {}
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (ticker) ticker, close
            FROM prices_daily
            WHERE ticker = ANY(%s)
              AND close IS NOT NULL AND close <> 'NaN'::float8
            ORDER BY ticker, date DESC
            """,
            (tickers,),
        )
        return {r["ticker"]: float(r["close"]) for r in cur.fetchall()}


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set in .env")
    user_id = UUID(s.app_user_id)

    positions = position_repo.list_for_user(user_id)
    tickers = sorted({p["ticker"] for p in positions})
    if not tickers:
        raise SystemExit(f"No positions for user {user_id}")
    account_id = positions[0]["account_id"]
    if not isinstance(account_id, UUID):
        account_id = UUID(str(account_id))
    print(f"Scoring {len(tickers)} holdings in account {account_id}: {tickers}")

    scored = score_universe(
        tickers,
        held_tickers=set(tickers),
        user_id=user_id,
        account_id=account_id,
    )

    prices = _latest_close(tickers)
    shares_by_ticker = {p["ticker"]: Decimal(str(p["shares"] or 0)) for p in positions}
    market_values = {t: float(shares_by_ticker.get(t, 0)) * prices.get(t, 0.0) for t in tickers}
    portfolio_value = sum(market_values.values())

    print(f"\nPortfolio market value: ${portfolio_value:,.2f}\n")
    header = (
        f"  {'ticker':<6} {'z':>7} {'tgt%':>6} {'cur%':>6} {'drift':>7} "
        f"{'rec':<8} {'$ delta':>10} {'sh delta':>9}"
    )
    print(header)
    print(f"  {'-' * (len(header) - 2)}")

    target_sum = 0.0
    for t in tickers:
        r = scored.get(t, {})
        z = r.get("composite_zscore")
        tgt = r.get("target_weight_pct")
        drift = r.get("drift_pp")
        rec = r.get("recommendation") or "-"
        cur_w = None
        if portfolio_value > 0:
            cur_w = market_values[t] / portfolio_value * 100
        target_sum += float(tgt) if tgt is not None else 0.0

        z_str = f"{float(z):+.2f}" if z is not None else "  n/a"
        tgt_str = f"{float(tgt):.1f}" if tgt is not None else " n/a"
        cur_str = f"{cur_w:.1f}" if cur_w is not None else " n/a"
        drift_str = f"{float(drift):+.1f}" if drift is not None else "  n/a"

        dollar_delta = None
        share_delta = None
        price = prices.get(t)
        if tgt is not None and cur_w is not None and portfolio_value > 0:
            target_dollars = float(tgt) / 100.0 * portfolio_value
            dollar_delta = target_dollars - market_values[t]
            if price:
                share_delta = dollar_delta / price
        ddol_str = f"${dollar_delta:+,.0f}" if dollar_delta is not None else "       n/a"
        dsh_str = f"{share_delta:+.1f}" if share_delta is not None else "      n/a"

        print(
            f"  {t:<6} {z_str:>7} {tgt_str:>6} {cur_str:>6} {drift_str:>7} "
            f"{rec:<8} {ddol_str:>10} {dsh_str:>9}"
        )

    cash_headroom = max(0.0, 100.0 - target_sum)
    over = max(0.0, target_sum - 100.0)
    print()
    print(f"  Target sum:    {target_sum:5.1f}%")
    if over > 0:
        print(f"  Over-allocated by {over:.1f}pp — must rotate out of lower-conviction names.")
    else:
        print(f"  Cash headroom: {cash_headroom:5.1f}%")


if __name__ == "__main__":
    main()
