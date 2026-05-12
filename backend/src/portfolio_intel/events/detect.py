"""Top-level event detection: orchestrates per-source detectors and persists events.

Each detector returns a list of (event_type, occurred_at, source_url, materiality, raw_data).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any, Iterable

from ..db.repositories import events as event_repo
from . import analyst, drift, earnings, filings, insider, price_volume, recommendation_change

log = logging.getLogger(__name__)


def detect_all_for_ticker(
    ticker: str,
    *,
    user_id=None,
    account_id=None,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    since = since or (datetime.utcnow() - timedelta(days=14))
    detected: list[dict[str, Any]] = []
    for fn in (
        filings.detect,
        earnings.detect,
        analyst.detect,
        price_volume.detect,
        insider.detect,
    ):
        try:
            detected.extend(fn(ticker, since=since))
        except Exception as exc:  # noqa: BLE001
            log.warning("event detector %s failed for %s: %s", fn.__module__, ticker, exc)

    if user_id and account_id:
        try:
            detected.extend(drift.detect(account_id=account_id, ticker=ticker))
        except Exception as exc:  # noqa: BLE001
            log.warning("drift detector failed for %s: %s", ticker, exc)

    try:
        detected.extend(recommendation_change.detect(ticker))
    except Exception as exc:  # noqa: BLE001
        log.warning("recommendation_change detector failed for %s: %s", ticker, exc)

    persisted: list[dict[str, Any]] = []
    for ev in detected:
        cluster_id = event_repo.get_or_create_cluster(
            ticker, ev["occurred_at"].date() if isinstance(ev["occurred_at"], datetime) else ev["occurred_at"]
        )
        event_id = event_repo.insert_event(
            ticker=ticker,
            event_type=ev["event_type"],
            occurred_at=ev["occurred_at"],
            source=ev.get("source", "unknown"),
            source_url=ev.get("source_url"),
            materiality_score=ev.get("materiality_score"),
            raw_data=ev.get("raw_data"),
            cluster_id=cluster_id,
        )
        event_repo.increment_cluster_count(cluster_id)
        persisted.append({**ev, "id": event_id, "cluster_id": cluster_id})
    return persisted


def coalesce_likely_drivers(persisted_events: Iterable[dict[str, Any]]) -> dict[str, str]:
    """For each cluster_id, infer a one-line driver string from the events present.

    Rule-based; LLM-driven inference is added in Phase 2.
    """
    by_cluster: dict[str, list[dict[str, Any]]] = {}
    for ev in persisted_events:
        cid = ev.get("cluster_id")
        if cid:
            by_cluster.setdefault(str(cid), []).append(ev)

    drivers: dict[str, str] = {}
    for cid, evs in by_cluster.items():
        types = {e["event_type"] for e in evs}
        if "earnings_beat" in types or "earnings_miss" in types:
            drivers[cid] = "Earnings release driver"
        elif "filing_8k" in types:
            drivers[cid] = "Material 8-K filing driver"
        elif "analyst_upgrade" in types or "analyst_downgrade" in types or "pt_change_up" in types or "pt_change_down" in types:
            drivers[cid] = "Analyst action driver"
        elif "insider_sale_significant" in types:
            drivers[cid] = "Material insider transaction"
        elif "drift_alert" in types:
            drivers[cid] = "Position drift exceeds threshold"
        elif "price_anomaly_up" in types or "price_anomaly_down" in types:
            drivers[cid] = "Material price movement"
        elif "recommendation_change" in types:
            drivers[cid] = "Recommendation bucket change"
        else:
            drivers[cid] = "Multiple signals, no single driver inferred"
    return drivers
