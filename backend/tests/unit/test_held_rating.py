"""One shared score, a different rating per holder, computed on read."""

import json
from contextlib import nullcontext
from uuid import UUID

import pytest

from portfolio_intel.portfolio import snapshot
from portfolio_intel.theses.generate import with_rating

OVERWEIGHT, ON_TARGET = UUID(int=1), UUID(int=2)


def _row(ticker, *, shares, target, is_etf=False, z=0.0, stored="HOLD"):
    return {
        "id": ticker, "ticker": ticker, "shares": shares, "target_weight_pct": target, "cost_basis": None,
        "realized_gain": 0, "acquired_at": None, "theme_weights": None, "market_cap_bucket": "mega",
        "is_etf": is_etf, "price": 10.0, "composite_zscore": z, "recommendation": stored,
    }


# Both accounts see the same score for AAPL; only the size of the position differs.
ACCOUNTS = {
    OVERWEIGHT: [_row("AAPL", shares=30, target=5), _row("VOO", shares=70, target=95, is_etf=True)],
    ON_TARGET: [_row("AAPL", shares=6, target=5), _row("VOO", shares=94, target=95, is_etf=True)],
}


class _Cursor:
    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, _sql, params):
        self.rows = ACCOUNTS[UUID(params["account_id"])]

    def fetchall(self):
        return self.rows


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(snapshot, "get_db", lambda: nullcontext(_Cursor()))
    monkeypatch.setattr(snapshot.tx_repo, "cash_balance", lambda _: 0)
    monkeypatch.setattr(snapshot.tx_repo, "total_deposits", lambda _: 0)
    monkeypatch.setattr(snapshot.position_repo, "list_for_user", lambda user: [{"account_id": user}])


def test_two_users_get_different_ratings_from_the_same_score():
    assert snapshot.held_ratings(OVERWEIGHT)["AAPL"] == "TRIM"
    assert snapshot.held_ratings(ON_TARGET)["AAPL"] == "HOLD"
    assert ACCOUNTS[OVERWEIGHT][0]["recommendation"] == "HOLD"  # stored rating untouched


def test_funds_keep_the_stored_rating():
    assert snapshot.held_ratings(OVERWEIGHT)["VOO"] == "HOLD"


def test_thesis_input_carries_the_holder_rating():
    block = json.dumps({"factor_scores": {"recommendation_from_factor_engine": "HOLD", "confidence": 0.5}}, indent=2)
    assert with_rating(block, "HOLD") == block
    assert json.loads(with_rating(block, "TRIM"))["factor_scores"]["recommendation_from_factor_engine"] == "TRIM"
