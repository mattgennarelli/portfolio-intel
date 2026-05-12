"""Cluster events into per-ticker per-day groups, then assign a likely_driver.

The detect.py pipeline already creates clusters at insert time. This module provides
post-processing helpers that the alert pipeline calls for driver inference.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from ..db.repositories import events as event_repo

log = logging.getLogger(__name__)


def list_today_clusters() -> list[dict[str, Any]]:
    return event_repo.list_clusters_for_date(date.today())


def update_cluster_driver(cluster_id, driver: str) -> None:
    event_repo.update_cluster_driver(cluster_id, driver)
