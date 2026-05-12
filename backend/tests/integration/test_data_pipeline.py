"""Integration: yfinance is reachable and returns parseable history.

Marked as integration; skipped in CI by default unless network available.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = pytest.mark.integration


def test_yfinance_history_for_aapl():
    pytest.importorskip("yfinance")
    from portfolio_intel.data.yfinance_client import YFinanceClient
    yf = YFinanceClient()
    history = yf.get_history("AAPL", since=date.today() - timedelta(days=10))
    assert not history.empty
    assert "close" in history.columns
