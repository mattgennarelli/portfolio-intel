"""Unit tests for the Thesis Pydantic schema validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from portfolio_intel.theses.schema import Citation, Thesis


def _valid_payload():
    return {
        "headline": "OKLO is binary on NRC pathway timing within the next 18 to 24 months",
        "bull_case": "First-mover SMR with NRC traction. Defense and data center demand strong. Pre-revenue but commercially de-risked.",
        "bear_case": "Pre-revenue. Permitting risk material. Capital-intensive scale-up uncertain.",
        "narrative": "OKLO scores positive on momentum and sentiment but bottom-quintile on quality and value because it has no revenue. " * 6,
        "thesis_break_conditions": [
            "NRC denies or materially delays construction permit beyond 2027",
            "Liquidity runway falls below 18 months without committed financing",
            "Customer pipeline contracts under 100 MW for two consecutive quarters",
        ],
        "what_changed_since_last": None,
        "llm_disagreement": "Factor model is bearish on quality but the binary milestone dynamic is not factor-explainable.",
        "key_metrics": {"cash_runway_quarters": 12},
        "citations": [
            Citation(type="sec_filing", url="https://sec.gov/x", excerpt="quote", published_at="2026-04-01").model_dump(),
        ],
    }


def test_valid_payload_passes():
    Thesis.model_validate(_valid_payload())


def test_short_headline_rejected():
    payload = _valid_payload()
    payload["headline"] = "too short"
    with pytest.raises(ValidationError):
        Thesis.model_validate(payload)


def test_short_break_condition_rejected():
    payload = _valid_payload()
    payload["thesis_break_conditions"] = ["risk increases"]
    with pytest.raises(ValidationError):
        Thesis.model_validate(payload)


def test_invalid_citation_type_rejected():
    payload = _valid_payload()
    payload["citations"] = [{"type": "tweet", "url": "x"}]
    with pytest.raises(ValidationError):
        Thesis.model_validate(payload)


def test_missing_break_conditions_rejected():
    payload = _valid_payload()
    payload["thesis_break_conditions"] = []
    with pytest.raises(ValidationError):
        Thesis.model_validate(payload)
