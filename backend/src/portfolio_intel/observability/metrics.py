"""Lightweight metric helpers — used by jobs to record duration / counts."""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Iterator


@contextmanager
def timed(label: str) -> Iterator[dict]:
    """Context manager that records elapsed time into the yielded dict."""
    out = {"label": label, "elapsed_ms": 0}
    t0 = time.monotonic()
    try:
        yield out
    finally:
        out["elapsed_ms"] = int((time.monotonic() - t0) * 1000)
