"""The request the LLM client sends must be one every routed model accepts."""

from types import SimpleNamespace

import pytest

from portfolio_intel.llm import client as client_module


@pytest.mark.parametrize("purpose", ["tier1_nightly_thesis", "tier1_event_triggered_thesis"])
def test_no_sampling_parameters_by_default(monkeypatch, purpose):
    sent = {}

    def create(**kwargs):
        sent.update(kwargs)
        usage = SimpleNamespace(input_tokens=1, output_tokens=1)
        return SimpleNamespace(content=[], usage=usage)

    fake = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setattr(client_module.anthropic, "Anthropic", lambda **_: fake)
    monkeypatch.setattr(client_module.cost_tracker, "assert_within_budget", lambda: None)
    monkeypatch.setattr(client_module.cost_tracker, "log_cost", lambda **_: None)

    client_module.LLMClient().call(
        purpose=purpose, system_prompt="s", cached_static_context="", dynamic_context="", instruction="i"
    )

    assert sent["model"]
    assert not {"temperature", "top_p", "top_k"} & sent.keys()
