"""Structured logging via structlog + optional Logfire."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from ..config import get_settings


def configure_logging() -> None:
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(level=level, stream=sys.stdout, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )

    if settings.logfire_token:
        try:
            import logfire
            logfire.configure(token=settings.logfire_token, service_name="portfolio-intel")
        except ImportError:
            pass


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
