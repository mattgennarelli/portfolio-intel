"""Regression test for the NaN/JSON crash: event detection failed for every
held ticker because `closes.pct_change()` produces NaN on the first row (and
Inf on a zero-price day), which Python's `json` module serializes but
Postgres's JSONB parser rejects on insert. See FAILURES.md."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

import pandas as pd

from portfolio_intel.data.yfinance_client import YFinanceClient
from portfolio_intel.events import price_volume


def _history(closes: list[float], start: date) -> pd.DataFrame:
    idx = [start + timedelta(days=i) for i in range(len(closes))]
    return pd.DataFrame({"close": closes}, index=idx)


def test_first_row_nan_from_pct_change_is_skipped_not_persisted(monkeypatch):
    # pct_change() always yields NaN on the very first row — this alone
    # reproduced the original crash for every ticker, every run.
    start = date.today() - timedelta(days=5)
    df = _history([100.0, 101.0, 102.0], start)
    monkeypatch.setattr(YFinanceClient, "get_history", lambda self, ticker, since: df)

    events = price_volume.detect("TEST", since=datetime.utcnow() - timedelta(days=5))

    for evt in events:
        r = evt["raw_data"]["return_pct"]
        assert not math.isnan(r)
        assert not math.isinf(r)


def test_zero_price_day_produces_inf_and_is_skipped(monkeypatch):
    # A zero/duplicate-then-jump price (bad or missing data from the provider)
    # sends pct_change() to +Inf, not NaN — same downstream JSON failure mode.
    start = date.today() - timedelta(days=5)
    df = _history([50.0, 0.0, 50.0], start)
    monkeypatch.setattr(YFinanceClient, "get_history", lambda self, ticker, since: df)

    events = price_volume.detect("TEST", since=datetime.utcnow() - timedelta(days=5))

    for evt in events:
        r = evt["raw_data"]["return_pct"]
        assert not math.isnan(r)
        assert not math.isinf(r)


def test_no_event_raw_data_contains_non_finite_floats(monkeypatch):
    # Big, obviously-triggering move alongside the zero-price day — confirms
    # detect() still surfaces real anomalies while filtering only the
    # non-finite ones, rather than swallowing everything.
    start = date.today() - timedelta(days=5)
    df = _history([100.0, 0.0, 100.0, 140.0], start)
    monkeypatch.setattr(YFinanceClient, "get_history", lambda self, ticker, since: df)

    events = price_volume.detect("TEST", since=datetime.utcnow() - timedelta(days=5))

    assert len(events) >= 1
    for evt in events:
        assert math.isfinite(evt["raw_data"]["return_pct"])
        assert math.isfinite(evt["materiality_score"])
