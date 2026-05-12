"""Phase 2: train XGBoost classifier on the feature matrix."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

log = logging.getLogger(__name__)

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def train_classifier(df: pd.DataFrame, *, feature_cols: list[str], label_col: str = "alpha_90d") -> dict[str, Any]:
    df = df.dropna(subset=feature_cols + [label_col])
    if df.empty:
        return {"trained": False, "reason": "no rows after dropna"}
    df["label"] = pd.qcut(df[label_col], q=5, labels=False, duplicates="drop")
    X = df[feature_cols].values
    y = df["label"].astype(int).values
    model = xgb.XGBClassifier(
        n_estimators=400,
        max_depth=4,
        learning_rate=0.05,
        objective="multi:softprob",
        num_class=int(y.max() + 1),
        n_jobs=-1,
    )
    model.fit(X, y)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    artifact = ARTIFACTS_DIR / "v1_xgb_latest.joblib"
    joblib.dump({"model": model, "feature_cols": feature_cols}, artifact)
    return {"trained": True, "artifact": str(artifact), "n_rows": len(df)}
