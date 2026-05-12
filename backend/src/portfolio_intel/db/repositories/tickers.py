"""Repository for `tickers` table."""

from __future__ import annotations

from typing import Any, Iterable

from psycopg.types.json import Json

from ..client import get_db


def upsert_ticker(
    ticker: str,
    *,
    name: str | None = None,
    cik: str | None = None,
    sector: str | None = None,
    industry: str | None = None,
    market_cap_value: int | None = None,
    is_etf: bool = False,
    in_universe: bool = True,
) -> None:
    bucket = _market_cap_bucket(market_cap_value)
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO tickers (ticker, name, cik, sector, industry, market_cap_bucket,
                                 market_cap_value, is_etf, in_universe, last_refreshed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (ticker) DO UPDATE SET
              name = COALESCE(EXCLUDED.name, tickers.name),
              cik = COALESCE(EXCLUDED.cik, tickers.cik),
              sector = COALESCE(EXCLUDED.sector, tickers.sector),
              industry = COALESCE(EXCLUDED.industry, tickers.industry),
              market_cap_bucket = COALESCE(EXCLUDED.market_cap_bucket, tickers.market_cap_bucket),
              market_cap_value = COALESCE(EXCLUDED.market_cap_value, tickers.market_cap_value),
              is_etf = EXCLUDED.is_etf,
              in_universe = EXCLUDED.in_universe,
              last_refreshed_at = now()
            """,
            (ticker, name, cik, sector, industry, bucket, market_cap_value, is_etf, in_universe),
        )


def bulk_upsert(rows: Iterable[dict[str, Any]]) -> int:
    n = 0
    with get_db() as conn:
        with conn.cursor() as cur:
            for row in rows:
                cur.execute(
                    """
                    INSERT INTO tickers (ticker, name, cik, sector, industry, market_cap_bucket,
                                         market_cap_value, is_etf, in_universe, last_refreshed_at)
                    VALUES (%(ticker)s, %(name)s, %(cik)s, %(sector)s, %(industry)s, %(market_cap_bucket)s,
                            %(market_cap_value)s, %(is_etf)s, %(in_universe)s, now())
                    ON CONFLICT (ticker) DO UPDATE SET
                      name = COALESCE(EXCLUDED.name, tickers.name),
                      cik = COALESCE(EXCLUDED.cik, tickers.cik),
                      sector = COALESCE(EXCLUDED.sector, tickers.sector),
                      industry = COALESCE(EXCLUDED.industry, tickers.industry),
                      market_cap_bucket = COALESCE(EXCLUDED.market_cap_bucket, tickers.market_cap_bucket),
                      market_cap_value = COALESCE(EXCLUDED.market_cap_value, tickers.market_cap_value),
                      is_etf = EXCLUDED.is_etf,
                      in_universe = EXCLUDED.in_universe,
                      last_refreshed_at = now()
                    """,
                    {
                        "ticker": row["ticker"],
                        "name": row.get("name"),
                        "cik": row.get("cik"),
                        "sector": row.get("sector"),
                        "industry": row.get("industry"),
                        "market_cap_bucket": _market_cap_bucket(row.get("market_cap_value")),
                        "market_cap_value": row.get("market_cap_value"),
                        "is_etf": row.get("is_etf", False),
                        "in_universe": row.get("in_universe", True),
                    },
                )
                n += 1
    return n


def list_universe(in_universe_only: bool = True) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM tickers WHERE in_universe = %s ORDER BY ticker",
                (in_universe_only,),
            )
            return cur.fetchall()


def get_ticker(ticker: str) -> dict[str, Any] | None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tickers WHERE ticker = %s", (ticker,))
            return cur.fetchone()


def get_by_sector(sector: str) -> list[dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM tickers WHERE sector = %s AND in_universe = TRUE",
                (sector,),
            )
            return cur.fetchall()


def _market_cap_bucket(value: int | None) -> str | None:
    if value is None:
        return None
    if value >= 200_000_000_000:
        return "mega"
    if value >= 10_000_000_000:
        return "large"
    if value >= 2_000_000_000:
        return "mid"
    if value >= 300_000_000:
        return "small"
    return "micro"
