"""Tier 1 nightly job: per-holding event detection + thesis regeneration if triggered + alerts.

Runs at 1am ET / 5am UTC. Event-driven: theses regenerate only when triggers fire or
the 90-day floor elapses.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from uuid import UUID

from ..config import get_settings
from ..constants import THESIS_REGENERATION_FLOOR_DAYS
from ..db.client import get_db
from ..db.repositories import positions as position_repo
from ..db.repositories import theses as thesis_repo
from ..events.detect import detect_all_for_ticker, coalesce_likely_drivers
from ..events.cluster import update_cluster_driver
from ..factors.score import score_universe
from ..alerts.deliver import dispatch_alerts_for_day
from ..portfolio.theme_classifier import classify as classify_theme
from ..theses.generate import generate_thesis
from ._common import dry_run, job_run

log = logging.getLogger(__name__)


def main() -> None:
    s = get_settings()
    if not s.app_user_id:
        log.error("APP_USER_ID not set — cannot run nightly_tier1")
        return

    user_id = UUID(s.app_user_id)
    today = date.today()

    with job_run("nightly_tier1") as state:
        positions = position_repo.list_for_user(user_id)
        holdings = [p for p in positions if p.get("ticker")]
        tickers = sorted({p["ticker"] for p in holdings})
        log.info("nightly_tier1: %d holdings, dry_run=%s", len(tickers), dry_run())
        if dry_run() or not tickers:
            state["records_processed"] = len(tickers)
            return

        _ensure_themes_classified(tickers, state)

        account_ids = {p["account_id"] for p in holdings}
        if len(account_ids) == 1:
            score_universe(
                tickers,
                held_tickers=set(tickers),
                user_id=user_id,
                account_id=next(iter(account_ids)),
            )
        else:
            for acct_id in account_ids:
                acct_tickers = sorted({p["ticker"] for p in holdings if p["account_id"] == acct_id})
                score_universe(
                    acct_tickers,
                    held_tickers=set(acct_tickers),
                    user_id=user_id,
                    account_id=acct_id,
                )

        all_events: list[dict] = []
        for p in holdings:
            ticker = p["ticker"]
            account_id = p["account_id"]
            try:
                events = detect_all_for_ticker(
                    ticker,
                    user_id=user_id,
                    account_id=account_id,
                    since=datetime.utcnow() - timedelta(days=2),
                )
                all_events.extend(events)
            except Exception as exc:  # noqa: BLE001
                state["errors"].append(f"{ticker} event detect: {exc}")

        drivers = coalesce_likely_drivers(all_events)
        for cid, driver in drivers.items():
            try:
                update_cluster_driver(cid, driver)
            except Exception as exc:  # noqa: BLE001
                state["errors"].append(f"cluster driver: {exc}")

        for p in holdings:
            ticker = p["ticker"]
            account_id = p["account_id"]
            try:
                triggered = _has_trigger(all_events, ticker)
                days_since = thesis_repo.days_since_last_thesis(user_id, ticker)
                needs_regen = triggered or days_since is None or days_since >= THESIS_REGENERATION_FLOOR_DAYS
                if needs_regen:
                    purpose = "tier1_event_triggered_thesis" if triggered else "tier1_nightly_thesis"
                    generate_thesis(
                        user_id=user_id,
                        account_id=account_id,
                        ticker=ticker,
                        purpose=purpose,
                        trigger_reason=("event" if triggered else "90d_floor"),
                    )
                    state["records_processed"] += 1
            except Exception as exc:  # noqa: BLE001
                state["errors"].append(f"{ticker} thesis: {exc}")

        try:
            sent = dispatch_alerts_for_day(user_id=user_id, today=today)
            state["metadata"]["alerts_sent"] = len(sent)
        except Exception as exc:  # noqa: BLE001
            state["errors"].append(f"alert dispatch: {exc}")


def _ensure_themes_classified(tickers: list[str], state: dict) -> None:
    """ADR 011 rev 5: lazy theme classification at tier-1 entry. No-op if cached."""
    from ..db.repositories import tickers as ticker_repo

    for ticker in tickers:
        info = ticker_repo.get_ticker(ticker)
        if info and info.get("theme_weights"):
            continue
        try:
            classify_theme(ticker)
        except Exception as exc:  # noqa: BLE001
            state["errors"].append(f"{ticker} theme classify: {exc}")


def _has_trigger(events: list[dict], ticker: str) -> bool:
    for e in events:
        if e.get("ticker") != ticker:
            continue
        et = e.get("event_type")
        if et in (
            "filing_8k", "filing_10k", "filing_10q",
            "earnings_beat", "earnings_miss",
            "analyst_upgrade", "analyst_downgrade", "pt_change_up", "pt_change_down",
            "price_anomaly_up", "price_anomaly_down",
            "insider_sale_significant", "insider_buy_significant",
            "drift_alert", "recommendation_change",
        ):
            return True
    return False


if __name__ == "__main__":
    main()
