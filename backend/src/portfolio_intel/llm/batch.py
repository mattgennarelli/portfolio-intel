"""Anthropic Message Batches API wrapper.

Used by Tier 1 nightly thesis generation and other background bulk jobs.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import anthropic

from ..config import get_settings

log = logging.getLogger(__name__)


def submit_batch(requests: list[dict[str, Any]]) -> str:
    """Submit a list of message-create requests as a single batch. Returns batch id."""
    s = get_settings()
    client = anthropic.Anthropic(api_key=s.anthropic_api_key)
    batch = client.messages.batches.create(requests=requests)
    return batch.id


def wait_for_batch(batch_id: str, *, poll_seconds: int = 30, max_wait_seconds: int = 24 * 3600) -> dict[str, Any]:
    """Poll the batch until completion. Returns the batch object."""
    s = get_settings()
    client = anthropic.Anthropic(api_key=s.anthropic_api_key)
    started = time.time()
    while True:
        batch = client.messages.batches.retrieve(batch_id)
        if batch.processing_status in ("ended", "canceled", "expired"):
            return batch.model_dump() if hasattr(batch, "model_dump") else dict(batch)
        if time.time() - started > max_wait_seconds:
            raise TimeoutError(f"Batch {batch_id} did not complete within {max_wait_seconds}s")
        time.sleep(poll_seconds)


def fetch_results(batch_id: str) -> list[dict[str, Any]]:
    s = get_settings()
    client = anthropic.Anthropic(api_key=s.anthropic_api_key)
    return list(client.messages.batches.results(batch_id))
