"""pytest entrypoint for the eval runner. Fails when fixtures are missing or stale."""

from __future__ import annotations

import pytest

from .runner import main


@pytest.mark.evals
def test_gold_set_passes():
    assert main() == 0
