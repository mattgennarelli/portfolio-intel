"""Unit tests for the pure action-state dedup + merge logic."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from portfolio_intel.actions.state import dedupe_key, merge_proposals
from portfolio_intel.actions.types import Action, ActionKind, Trigger


def _action(trigger=Trigger.SLOT_GAP, kind=ActionKind.BUY, ticker="VTI", slot="broad_core", mag=10.0, narrative="x"):
    return Action(
        kind=kind,
        trigger=trigger,
        ticker=ticker,
        target_slot_kind=slot,
        magnitude_pct=mag,
        narrative=narrative,
    )


def test_dedupe_key_includes_trigger_ticker_slot():
    a = _action()
    key = dedupe_key(a)
    assert "slot_gap" in key
    assert "VTI" in key
    assert "broad_core" in key


def test_dedupe_key_handles_no_ticker():
    a = _action(ticker=None, slot=None, trigger=Trigger.REGIME_SHIFT)
    key = dedupe_key(a)
    assert "regime_shift" in key
    assert "*" in key


def test_merge_insert_when_no_existing_row():
    proposals = [_action()]
    decisions = merge_proposals(proposals=proposals, existing=[])
    assert len(decisions) == 1
    assert decisions[0].kind == "insert"


def test_merge_update_when_existing_suggested_row():
    proposals = [_action(narrative="updated")]
    existing = [{
        "dedupe_key": dedupe_key(_action()),
        "state": "suggested",
        "snoozed_until": None,
    }]
    decisions = merge_proposals(proposals=proposals, existing=existing)
    assert len(decisions) == 1
    assert decisions[0].kind == "update"
    assert decisions[0].action.narrative == "updated"


def test_merge_suppresses_acted_proposal():
    """If the user already acted on this action, don't re-surface it."""
    proposals = [_action()]
    existing = [{
        "dedupe_key": dedupe_key(_action()),
        "state": "acted",
        "snoozed_until": None,
    }]
    decisions = merge_proposals(proposals=proposals, existing=existing)
    assert decisions == []  # no insert, no update — just suppress


def test_merge_suppresses_dismissed_proposal():
    proposals = [_action()]
    existing = [{
        "dedupe_key": dedupe_key(_action()),
        "state": "dismissed",
        "snoozed_until": None,
    }]
    decisions = merge_proposals(proposals=proposals, existing=existing)
    assert decisions == []


def test_merge_suppresses_active_snooze():
    """A snooze that hasn't expired suppresses re-surfacing."""
    proposals = [_action()]
    now = datetime.now(tz=timezone.utc)
    existing = [{
        "dedupe_key": dedupe_key(_action()),
        "state": "snoozed",
        "snoozed_until": now + timedelta(days=3),
    }]
    decisions = merge_proposals(proposals=proposals, existing=existing, now=now)
    assert decisions == []


def test_merge_expired_snooze_re_surfaces_as_update():
    proposals = [_action()]
    now = datetime.now(tz=timezone.utc)
    existing = [{
        "dedupe_key": dedupe_key(_action()),
        "state": "snoozed",
        "snoozed_until": now - timedelta(days=1),
    }]
    decisions = merge_proposals(proposals=proposals, existing=existing, now=now)
    assert len(decisions) == 1
    assert decisions[0].kind == "update"


def test_merge_marks_stale_when_existing_no_longer_proposed():
    """An existing 'suggested' row whose dedupe_key isn't in proposals → stale."""
    existing = [{
        "dedupe_key": dedupe_key(_action(ticker="XYZ")),
        "state": "suggested",
        "snoozed_until": None,
    }]
    decisions = merge_proposals(proposals=[], existing=existing)
    assert len(decisions) == 1
    assert decisions[0].kind == "stale"


def test_merge_preserves_terminal_states_when_no_longer_proposed():
    """If the user already acted/dismissed, do NOT touch the row again."""
    existing = [
        {"dedupe_key": "x|A|*", "state": "acted", "snoozed_until": None},
        {"dedupe_key": "y|B|*", "state": "dismissed", "snoozed_until": None},
    ]
    decisions = merge_proposals(proposals=[], existing=existing)
    assert decisions == []
