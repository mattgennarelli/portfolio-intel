"""Database connection helpers.

Two interfaces:
- `get_db()`: psycopg connection pool for raw SQL (used by repositories, jobs).
- `get_supabase()`: Supabase client for auth + storage (used by API layer).
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator

import psycopg
from psycopg_pool import ConnectionPool
from supabase import Client, create_client

from ..config import get_settings


@lru_cache(maxsize=1)
def _pool() -> ConnectionPool:
    settings = get_settings()
    return ConnectionPool(
        conninfo=settings.database_url,
        min_size=1,
        max_size=10,
        kwargs={"row_factory": psycopg.rows.dict_row},
    )


@contextmanager
def get_db() -> Iterator[psycopg.Connection]:
    """Yield a connection from the pool. Use as a context manager."""
    pool = _pool()
    with pool.connection() as conn:
        yield conn


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Supabase credentials missing — set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
