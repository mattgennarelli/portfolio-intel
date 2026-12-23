"""Safety-net test for events repo JSONB persistence.

`_json_nan_safe` is the last line of defense before `raw_data` hits
`Json(...)` in `insert_event` — detector-level guards (see
test_event_price_volume.py) should already keep NaN/Inf out, but this
confirms the persistence boundary itself degrades to `null` instead of
producing an invalid JSON payload if a future detector regresses.
"""

from __future__ import annotations

import json

from portfolio_intel.db.repositories.events import _json_nan_safe


def test_nan_float_becomes_none():
    assert _json_nan_safe(float("nan")) is None


def test_inf_and_neg_inf_become_none():
    assert _json_nan_safe(float("inf")) is None
    assert _json_nan_safe(float("-inf")) is None


def test_finite_float_passes_through_unchanged():
    assert _json_nan_safe(1.5) == 1.5


def test_nested_dict_and_list_are_sanitized():
    raw = {
        "return_pct": float("nan"),
        "nested": {"a": float("inf"), "b": 2.0},
        "series": [1.0, float("nan"), 3.0],
        "label": "price_anomaly_up",
    }
    safe = _json_nan_safe(raw)

    assert safe["return_pct"] is None
    assert safe["nested"]["a"] is None
    assert safe["nested"]["b"] == 2.0
    assert safe["series"] == [1.0, None, 3.0]
    assert safe["label"] == "price_anomaly_up"

    # The whole point: this must not raise, and the output must not contain
    # the raw `NaN`/`Infinity` tokens Postgres's JSONB parser rejects.
    dumped = json.dumps(safe)
    assert "NaN" not in dumped
    assert "Infinity" not in dumped


def test_none_and_scalars_pass_through():
    assert _json_nan_safe(None) is None
    assert _json_nan_safe("x") == "x"
    assert _json_nan_safe(3) == 3
