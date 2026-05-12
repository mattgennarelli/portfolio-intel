"""Base classes and helpers for data clients."""

from __future__ import annotations

import logging
from abc import ABC
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

log = logging.getLogger(__name__)


class DataClientError(Exception):
    """Recoverable data-client error worth retrying."""


class DataClientFatalError(Exception):
    """Unrecoverable error — credential failure, schema mismatch, etc."""


class DataClient(ABC):
    """Marker base class for all external-data clients."""

    name: str = "data_client"


def with_retries(
    *, attempts: int = 4, multiplier: float = 1.0, max_wait: float = 30.0
):
    """Decorator: retry transient HTTP errors with exponential backoff."""

    def decorator(fn):
        return retry(
            reraise=True,
            stop=stop_after_attempt(attempts),
            wait=wait_exponential(multiplier=multiplier, max=max_wait),
            retry=retry_if_exception_type((httpx.HTTPError, DataClientError)),
        )(fn)

    return decorator


def http_client(timeout: float = 20.0, headers: dict[str, str] | None = None) -> httpx.Client:
    return httpx.Client(timeout=timeout, headers=headers or {}, follow_redirects=True)
