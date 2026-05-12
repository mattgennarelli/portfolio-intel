"""Retry decorator for transient Anthropic errors."""

from __future__ import annotations

import logging
from typing import Any

import anthropic
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

log = logging.getLogger(__name__)


def with_retries(*, attempts: int = 4, max_wait: float = 30.0):
    return retry(
        reraise=True,
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=1.5, max=max_wait),
        retry=retry_if_exception_type(
            (anthropic.RateLimitError, anthropic.APITimeoutError, anthropic.APIConnectionError)
        ),
    )
