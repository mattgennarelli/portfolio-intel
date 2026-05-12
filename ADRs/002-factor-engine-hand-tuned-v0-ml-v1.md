# ADR 002 — Hand-tuned factor weights in v0, XGBoost in Phase 2

**Status:** Accepted
**Date:** 2026-05-11

## Context
The recommendation engine produces buckets (BUY/HOLD/AVOID/etc.) from a composite factor score. The composite is a weighted sum of six group z-scores (value, quality, growth, momentum, sentiment, technical). Two ways to set the weights: hand-tune from published academic literature, or train via ML on historical data.

## Decision
v0 ships with hand-tuned literature-informed weights stored in `factor_weight_versions` as `v0_handtuned_2026_05`. Phase 2 trains XGBoost on 5 years of FMP fundamentals + prices with walk-forward validation, deploys as `v1_xgb_<date>`, and runs both versions in parallel via shadow mode for A/B comparison before swap-over.

## Rationale
- **Time to first signal:** Hand-tuned weights ship in days, not weeks. Phase 2 ML requires data acquisition, feature engineering, training infrastructure, and validation — meaningful work that should not block the product.
- **Validation discipline preserved:** Hand-tuned weights are not trusted on faith. Shadow mode validation gates them before they go live (see [ADR 005](./005-shadow-mode-validation.md)). If they fail, we tune and document in `FAILURES.md` until they pass.
- **Literature is real:** Fama-French five-factor model, AQR's Quality Minus Junk, momentum literature (Jegadeesh-Titman), and short-interest research provide directional priors that beat random initialization.
- **Versioned table primitive:** The `factor_weight_versions` table makes swapping versions a single SQL update. There is no v0→v1 migration cost.
- **Interpretability bridge:** Hand-tuned v0 weights are inherently explainable. Phase 2 ML adds SHAP for per-prediction attribution. The transition gives users (and the LLM synthesis layer) consistent narrative structure.

## Consequences
- v0 recommendations are correct in direction but suboptimal in magnitude — accepted
- The dashboard must label which model version produced each recommendation (audit trail)
- Phase 2 model swap requires shadow comparison, not direct cutover — see ADR 005
- We need labeled forward-return data, sourced via FMP Starter ($22/mo) when Phase 2 begins
