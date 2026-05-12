"""Unit tests for alert format + severity (dedupe needs DB; covered in integration)."""

from __future__ import annotations

from portfolio_intel.alerts.format import format_cluster_message
from portfolio_intel.alerts.severity import severity_for_event_types


def test_severity_max_wins():
    assert severity_for_event_types({"news_spike", "recommendation_change"}) == "high"


def test_severity_critical_for_thesis_break():
    assert severity_for_event_types({"thesis_break_triggered"}) == "critical"


def test_severity_default_when_unknown():
    assert severity_for_event_types({"some_unknown_event"}) == "info"


def test_format_includes_recommendation_and_driver():
    msg = format_cluster_message(
        ticker="PLTR",
        severity="high",
        likely_driver="Material 8-K filing driver",
        events=[{"event_type": "filing_8k", "materiality_score": 0.6}],
        thesis_headline="Defense AI tailwinds",
        recommendation="ADD",
        composite_zscore=1.1,
    )
    assert "$PLTR" in msg
    assert "ADD" in msg
    assert "Material 8-K" in msg
