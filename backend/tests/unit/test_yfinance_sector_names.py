"""Ingested sector names must match the GICS names the composition layer looks up."""

from portfolio_intel.constants import SECTOR_ETF_MAP
from portfolio_intel.data import yfinance_client


def test_get_info_returns_gics_sector_names(monkeypatch):
    yahoo_names = [
        "Technology",
        "Healthcare",
        "Financial Services",
        "Consumer Cyclical",
        "Consumer Defensive",
        "Basic Materials",
        "Communication Services",
        "Energy",
        "Industrials",
        "Utilities",
        "Real Estate",
    ]
    for name in yahoo_names:

        class FakeTicker:
            def __init__(self, _symbol, sector=name):
                self.info = {"sector": sector}

        monkeypatch.setattr(yfinance_client.yf, "Ticker", FakeTicker)
        sector = yfinance_client.YFinanceClient().get_info("X")["sector"]
        assert sector in SECTOR_ETF_MAP, f"{name!r} became {sector!r}"
