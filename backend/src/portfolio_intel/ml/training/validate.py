"""Phase 2: out-of-sample validation metrics for trained ML model."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import classification_report


def validate(model, df: pd.DataFrame, *, feature_cols: list[str], label_col: str = "alpha_90d") -> dict[str, Any]:
    df = df.dropna(subset=feature_cols + [label_col])
    if df.empty:
        return {"valid": False, "reason": "no rows"}
    df["label"] = pd.qcut(df[label_col], q=5, labels=False, duplicates="drop").astype(int)
    pred = model.predict(df[feature_cols].values)
    return {
        "valid": True,
        "report": classification_report(df["label"].values, pred, output_dict=True),
        "n_rows": len(df),
    }
