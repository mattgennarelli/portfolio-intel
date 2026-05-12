"""yfinance wrapper — prices, fundamentals, basic info.

Free tier; no API key. Subject to rate limits and occasional 429s.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

import pandas as pd
import yfinance as yf

from .base import DataClient, with_retries

log = logging.getLogger(__name__)


class YFinanceClient(DataClient):
    name = "yfinance"

    @with_retries(attempts=3)
    def get_history(self, ticker: str, *, since: date, until: date | None = None) -> pd.DataFrame:
        """Return EOD price history. Columns: open/high/low/close/adj_close/volume, indexed by date."""
        end = until or datetime.utcnow().date()
        df = yf.download(
            ticker,
            start=since.isoformat(),
            end=end.isoformat(),
            progress=False,
            auto_adjust=False,
        )
        if df.empty:
            return df
        df = df.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Adj Close": "adj_close",
                "Volume": "volume",
            }
        )
        df.index = df.index.date
        return df

    @with_retries(attempts=3)
    def get_info(self, ticker: str) -> dict[str, Any]:
        """Snapshot of static info (sector, industry, market cap, etc.)."""
        t = yf.Ticker(ticker)
        info = t.info or {}
        return {
            "ticker": ticker,
            "name": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "market_cap_value": info.get("marketCap"),
            "exchange": info.get("exchange"),
            "country": info.get("country"),
            "is_etf": info.get("quoteType") == "ETF",
        }

    @with_retries(attempts=3)
    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Best-effort fundamentals snapshot. Returns latest values usable by the factor engine."""
        t = yf.Ticker(ticker)
        info = t.info or {}
        try:
            financials = t.financials.to_dict() if hasattr(t, "financials") else {}
        except Exception:
            financials = {}
        return {
            "pe_ttm": info.get("trailingPE"),
            "ps_ttm": info.get("priceToSalesTrailing12Months"),
            "pb": info.get("priceToBook"),
            "ev_ebitda": info.get("enterpriseToEbitda"),
            "fcf": info.get("freeCashflow"),
            "market_cap": info.get("marketCap"),
            "roe": info.get("returnOnEquity"),
            "roa": info.get("returnOnAssets"),
            "gross_margin": info.get("grossMargins"),
            "operating_margin": info.get("operatingMargins"),
            "profit_margin": info.get("profitMargins"),
            "debt_to_equity": info.get("debtToEquity"),
            "current_ratio": info.get("currentRatio"),
            "revenue_growth": info.get("revenueGrowth"),
            "earnings_growth": info.get("earningsGrowth"),
            "earnings_quarterly_growth": info.get("earningsQuarterlyGrowth"),
            "shares_short": info.get("sharesShort"),
            "short_ratio": info.get("shortRatio"),
            "dividend_yield": info.get("dividendYield"),
            "beta": info.get("beta"),
            "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
            "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
            "fetched_at": datetime.utcnow().isoformat(),
        }

    def batch_history(self, tickers: list[str], *, since: date) -> dict[str, pd.DataFrame]:
        """Pull EOD history for many tickers in a single yfinance call."""
        if not tickers:
            return {}
        df = yf.download(
            " ".join(tickers),
            start=since.isoformat(),
            progress=False,
            group_by="ticker",
            auto_adjust=False,
            threads=True,
        )
        out: dict[str, pd.DataFrame] = {}
        if isinstance(df.columns, pd.MultiIndex):
            for t in tickers:
                if t in df.columns.get_level_values(0):
                    sub = df[t].rename(
                        columns={
                            "Open": "open",
                            "High": "high",
                            "Low": "low",
                            "Close": "close",
                            "Adj Close": "adj_close",
                            "Volume": "volume",
                        }
                    )
                    sub.index = sub.index.date
                    out[t] = sub
        elif tickers:
            sub = df.rename(
                columns={
                    "Open": "open",
                    "High": "high",
                    "Low": "low",
                    "Close": "close",
                    "Adj Close": "adj_close",
                    "Volume": "volume",
                }
            )
            sub.index = sub.index.date
            out[tickers[0]] = sub
        return out
