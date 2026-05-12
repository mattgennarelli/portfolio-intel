"""Phase 2: SHAP per-prediction attributions for the LLM synthesis prompt."""

from __future__ import annotations

from typing import Any

import numpy as np


def top_contributions(*, shap_values: np.ndarray, feature_names: list[str], k: int = 5) -> list[dict[str, Any]]:
    pairs = sorted(zip(feature_names, shap_values), key=lambda p: abs(float(p[1])), reverse=True)[:k]
    return [{"feature": name, "shap": float(v)} for name, v in pairs]
