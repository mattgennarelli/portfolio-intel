"""Database connection helpers.

Two interfaces:
- `get_db()`: psycopg connection pool for raw SQL (used by repositories, jobs).
- `get_supabase()`: Supabase client for auth + storage (used by API layer).
"""

from __future__ import annotations

import atexit
from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg_pool import ConnectionPool
from supabase import Client, create_client

from ..config import get_settings


def psycopg_conninfo(database_url: str) -> tuple[str, dict]:
    """Return (conninfo, connect_kwargs) cleaned for psycopg.

    Strips Prisma-style query params (e.g. ``pgbouncer=true``) that psycopg rejects,
    and disables prepared statements when pgbouncer transaction pooling is in use.
    """
    parts = urlsplit(database_url)
    pgbouncer = "pgbouncer=true" in (parts.query or "")
    conninfo = urlunsplit(parts._replace(query=""))
    kwargs: dict = {"row_factory": psycopg.rows.dict_row}
    if pgbouncer:
        kwargs["prepare_threshold"] = None
    return conninfo, kwargs


@lru_cache(maxsize=1)
def _pool() -> ConnectionPool:
    settings = get_settings()
    conninfo, kwargs = psycopg_conninfo(settings.database_url)
    pool = ConnectionPool(
        conninfo=conninfo,
        min_size=1,
        max_size=10,
        kwargs=kwargs,
    )
    atexit.register(pool.close)
    return pool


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
