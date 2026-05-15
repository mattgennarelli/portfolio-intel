"""yfinance wrapper — prices, fundamentals, basic info.

Free tier; no API key. Subject to rate limits and occasional 429s.
"""

from __future__ import annotations

import logging
import os
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf

from .base import DataClient, with_retries

log = logging.getLogger(__name__)

_TZ_CACHE = Path(os.environ.get("YF_TZ_CACHE", Path(tempfile.gettempdir()) / "portfolio-intel-yf"))
_TZ_CACHE.mkdir(parents=True, exist_ok=True)
yf.set_tz_cache_location(str(_TZ_CACHE))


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
        # Newer yfinance always returns MultiIndex columns ('Close', 'TICKER'); flatten.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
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

    @with_retries(attempts=3)
    def get_etf_fundamentals(self, ticker: str) -> dict[str, Any]:
        """ETF-specific snapshot. Different field set than stocks — AUM, yield, category, etc."""
        t = yf.Ticker(ticker)
        info = t.info or {}
        nav = info.get("navPrice") or info.get("regularMarketPrice")
        avg_vol = info.get("averageVolume") or info.get("averageVolume10days")
        avg_dollar_volume = float(nav) * float(avg_vol) if nav and avg_vol else None
        return {
            "total_assets": info.get("totalAssets"),
            "nav_price": nav,
            "yield": info.get("yield"),
            "expense_ratio": info.get("annualReportExpenseRatio"),
            "three_year_avg_return": info.get("threeYearAverageReturn"),
            "five_year_avg_return": info.get("fiveYearAverageReturn"),
            "ytd_return": info.get("ytdReturn"),
            "beta_3y": info.get("beta3Year") or info.get("beta"),
            "average_volume": avg_vol,
            "avg_dollar_volume": avg_dollar_volume,
            "category": info.get("category"),
            "fund_family": info.get("fundFamily"),
            "fetched_at": datetime.utcnow().isoformat(),
        }

    @with_retries(attempts=3)
    def get_analyst_snapshot(self, ticker: str) -> dict[str, Any]:
        """Today's analyst-consensus fields from Ticker.info.

        Free replacement for Finnhub price_target / eps_estimates. Persisted daily so
        90-day deltas can be derived from the snapshot history (see factors.sentiment).
        """
        t = yf.Ticker(ticker)
        info = t.info or {}
        return {
            "target_mean_price": info.get("targetMeanPrice"),
            "target_high_price": info.get("targetHighPrice"),
            "target_low_price": info.get("targetLowPrice"),
            "target_median_price": info.get("targetMedianPrice"),
            "recommendation_mean": info.get("recommendationMean"),
            "num_analyst_opinions": info.get("numberOfAnalystOpinions"),
            "forward_eps": info.get("forwardEps"),
            "trailing_eps": info.get("trailingEps"),
            "forward_pe": info.get("forwardPE"),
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
            threads=2,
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
