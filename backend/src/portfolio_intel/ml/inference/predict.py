"""Phase 2: load trained ML artifact and produce per-ticker predictions."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def load_latest():
    path = ARTIFACTS_DIR / "v1_xgb_latest.joblib"
    if not path.exists():
        return None
    return joblib.load(path)


def predict(features: dict[str, float]) -> dict[str, Any]:
    bundle = load_latest()
    if not bundle:
        return {"available": False}
    model = bundle["model"]
    feature_cols = bundle["feature_cols"]
    x = np.asarray([[features.get(c, 0.0) for c in feature_cols]])
    proba = model.predict_proba(x)[0]
    return {"available": True, "predicted_class": int(np.argmax(proba)), "proba": proba.tolist()}
