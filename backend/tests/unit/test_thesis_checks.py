"""The checks applied to recorded and demo theses, in both directions."""

import pytest

from portfolio_intel.theses import context
from portfolio_intel.theses.weight_check import weight_errors
from tests.evals.hallucination_check import is_measurable
from tests.evals.recommendation_appropriateness import check_disagreement_names_bucket


@pytest.mark.parametrize(
    "condition",
    [
        "Revenue guidance is cut again within two quarters",
        "No replacement CFO is named within ninety days of the announcement",
        "A new CFO is not named within 90 days of the departure",
        "Azure growth falls below 25% year over year",
        "Data center revenue drops under >$3B in a quarter",
        "A competitor ships a chip with more than 1,000 TFLOPS",
        "Operating margin contracts by 200bps without a volume offset",
        "Construction has not started by March 2027",
        "The licence is not granted before Q3",
        "Net revenue retention falls for twelve consecutive months",
    ],
)
def test_accepts_numbers_and_dates(condition):
    assert is_measurable(condition)


@pytest.mark.parametrize(
    "condition",
    [
        "A regulatory action on interchange or network fees materially alters unit economics for mid-size processors",
        "OpenAI partnership is structurally altered or Microsoft discloses impairment of the OpenAI equity stake",
        "Margins fall above or over what management described",
        "Management files an 8-K under Item 4.02 about prior statements",
        "A rival launches GPT-6 and wins one of the major customers",
        "Sales drop below the level seen over the period",
    ],
)
def test_rejects_conditions_without_a_quantity_or_date(condition):
    assert not is_measurable(condition)


def test_catches_a_target_weight_stated_as_current():
    thesis = {
        "headline": "VOO at 39.8% weight breaches the 25% single-position cap; macro regime warrants no add.",
        "narrative": "VOO is currently at 39.82% — nearly 15 percentage points over the stated cap.",
    }
    errors = weight_errors(thesis, current=26.91, target=39.82, cap=25.0)
    assert len(errors) == 2


@pytest.mark.parametrize(
    "text",
    [
        "VOO is 26.9% of the portfolio against a 39.8% target weight.",
        "The position weighs about 27%, over the 25% single-position cap.",
        "The current weight is 26.9% and the target weight is 39.82%.",
        "Revenue grew 39% while the position stayed small.",
    ],
)
def test_accepts_weights_that_match_the_input(text):
    assert weight_errors({"narrative": text}, current=26.91, target=39.82, cap=25.0) == []


def test_position_state_labels_both_weights():
    block = context._dynamic_block(
        None, [], {"current_weight_pct": 26.91, "target_weight_pct": 39.82}, None, {}, {}
    )
    assert '"current_weight_pct": "26.91"' in block
    assert '"target_weight_pct": "39.82"' in block
    assert "Never state one as the other" in block


def test_build_sends_the_current_weight_from_the_snapshot(monkeypatch):
    monkeypatch.setattr(context.ticker_repo, "get_ticker", lambda t: None)
    for repo, name in [
        (context.profile_repo, "get_profile"),
        (context.profile_repo, "get_overrides"),
        (context.score_repo, "get_latest_score"),
        (context.thesis_repo, "get_current_thesis"),
    ]:
        monkeypatch.setattr(repo, name, lambda *a, **k: None)
    monkeypatch.setattr(context.event_repo, "list_recent_events", lambda *a, **k: [])
    monkeypatch.setattr(context.position_repo, "list_for_account", lambda a: [{"ticker": "VOO", "target_weight_pct": 39.82}])
    monkeypatch.setattr(
        context, "account_snapshot", lambda a: {"positions": [{"ticker": "VOO", "current_weight_pct": 26.914}]}
    )
    monkeypatch.setattr(context, "_cached_static_block", lambda *a: "")

    built = context.build(user_id=None, account_id=None, ticker="VOO")

    assert '"current_weight_pct": "26.91"' in built["dynamic"]


@pytest.mark.parametrize(
    ("text", "factor_bucket", "ok"),
    [
        (None, "HOLD", True),
        ("HOLD, not AVOID: the licence was granted.", "AVOID", True),
        ("STRONG_BUY, not BUY: the order book doubled.", "BUY", True),
        ("AVOID, not AVOID: stressing the risk.", "AVOID", False),
        ("Confidence is overstated because data is sparse.", "HOLD", False),
    ],
)
def test_disagreement_must_name_a_different_bucket(text, factor_bucket, ok):
    assert check_disagreement_names_bucket({"llm_disagreement": text}, factor_bucket) is ok
