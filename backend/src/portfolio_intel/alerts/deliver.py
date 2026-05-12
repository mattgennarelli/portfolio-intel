"""End-to-end alert dispatch for a given day across a user's holdings + watchlist."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from ..db.client import get_db
from ..db.repositories import alerts as alert_repo
from ..db.repositories import factor_scores as score_repo
from ..db.repositories import theses as thesis_repo
from . import format as fmt
from . import suppress
from .dedupe import should_send
from .severity import severity_for_event_types
from .telegram import send_message

log = logging.getLogger(__name__)


def dispatch_alerts_for_day(
    *, user_id: UUID, account_id: UUID | None = None, today: date | None = None
) -> list[dict[str, Any]]:
    today = today or date.today()
    sent: list[dict[str, Any]] = []

    clusters = _today_clusters_for_user(user_id=user_id, today=today)
    for cluster in clusters:
        ticker = cluster["ticker"]
        if suppress.is_ticker_muted(user_id, ticker):
            continue
        events = cluster["events"]
        event_types = {e["event_type"] for e in events}
        has_rec_change = "recommendation_change" in event_types

        if not should_send(
            user_id=user_id,
            ticker=ticker,
            today=today,
            new_event_types=event_types,
            has_recommendation_change=has_rec_change,
        ):
            continue

        thesis = thesis_repo.get_current_thesis(user_id, ticker, account_id)
        score = score_repo.get_latest_score(ticker)
        severity = severity_for_event_types(event_types)
        message = fmt.format_cluster_message(
            ticker=ticker,
            severity=severity,
            likely_driver=cluster.get("likely_driver"),
            events=events,
            thesis_headline=thesis.get("headline") if thesis else None,
            recommendation=thesis.get("recommendation") if thesis else (score.get("recommendation") if score else None),
            composite_zscore=float(score["composite_zscore"]) if score and score.get("composite_zscore") is not None else None,
        )

        alert_id = alert_repo.insert_alert(
            user_id=user_id,
            ticker=ticker,
            alert_date=today,
            cluster_id=cluster.get("cluster_id"),
            severity=severity,
            channel="telegram",
            message=message,
            account_id=account_id,
        )
        if alert_id is None:
            continue

        delivery = send_message(message)
        alert_repo.mark_delivered(alert_id, delivery)
        sent.append({"ticker": ticker, "alert_id": alert_id, "delivery": delivery})
    return sent


def _today_clusters_for_user(*, user_id: UUID, today: date) -> list[dict[str, Any]]:
    """Return today's event clusters limited to tickers the user holds or watchlists."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH user_tickers AS (
                  SELECT DISTINCT ticker FROM ticker_tiers
                  WHERE user_id = %s AND tier IN ('holding', 'watchlist')
                )
                SELECT c.id AS cluster_id, c.ticker, c.likely_driver,
                       json_agg(json_build_object(
                         'event_type', e.event_type,
                         'occurred_at', e.occurred_at,
                         'source', e.source,
                         'source_url', e.source_url,
                         'materiality_score', e.materiality_score
                       ) ORDER BY e.occurred_at) AS events
                FROM event_clusters c
                JOIN events e ON e.cluster_id = c.id
                JOIN user_tickers ut ON ut.ticker = c.ticker
                WHERE c.cluster_date = %s
                GROUP BY c.id, c.ticker, c.likely_driver
                ORDER BY c.ticker
                """,
                (str(user_id), today),
            )
            return [dict(row) for row in cur.fetchall()]
