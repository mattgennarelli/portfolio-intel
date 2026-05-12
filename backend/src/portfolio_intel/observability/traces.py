"""Logfire span helpers — wrap key operations with traces."""

from __future__ import annotations

import contextlib
from typing import Iterator


@contextlib.contextmanager
def span(name: str, **attrs) -> Iterator[None]:
    try:
        import logfire
        with logfire.span(name, **attrs):
            yield
    except ImportError:
        yield
