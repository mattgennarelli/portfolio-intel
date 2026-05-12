# ADR 010 — LLM as synthesis layer, not decision layer

**Status:** Accepted
**Date:** 2026-05-11

## Context
Two architectures for LLM-driven recommendation systems:

1. **LLM decides.** Feed the LLM all available data and ask "should we BUY, HOLD, or SELL?" The LLM is the recommendation engine.
2. **LLM synthesizes.** A deterministic factor model produces the recommendation. The LLM writes the narrative explaining the factors and adds qualitative context.

## Decision
The LLM synthesizes. The factor model decides. The recommendation bucket is written to the `theses` row by the factor engine; the LLM populates `narrative`, `bull_case`, `bear_case`, `thesis_break_conditions`, and `llm_disagreement` — but **never** overrides the bucket.

Disagreement is a first-class output. When the LLM reads the qualitative data and believes the factor model is missing something material, it populates `llm_disagreement` with a specific justification. The system surfaces this on the dashboard but does not auto-act on it.

## Rationale
- **Reproducibility.** Factor scores are deterministic given the same inputs. LLM outputs are not. Recommendations should be reproducible — narratives can vary
- **Auditability.** The recommendation lineage is `factor_weight_versions.weights × computed_features → composite_score → bucket`. Every input is logged. LLM-decided recommendations are opaque
- **Cost.** A factor computation is microseconds and free. An LLM call is hundreds of milliseconds and costs money. Routing only the synthesis through the LLM means most of the work is cheap
- **Failure mode.** If the LLM hallucinates or misreads context, the worst case is a misleading narrative, not a wrong recommendation
- **Disagreement is the interesting signal.** Quantitative-qualitative divergence is exactly when the user should pay attention. By naming and surfacing it explicitly, the system uses both signals

## Consequences
- Prompt engineering is constrained — the LLM is forbidden from rewriting recommendation buckets in its output
- The `theses.recommendation` field is set by the factor engine, copied into the LLM context as input, validated against the LLM output to detect attempted overrides (which would be a bug)
- Users who disagree with the system's bucket use the `user_ticker_overrides` table (`thesis_override`, `conviction_override`) — explicit and auditable
- Future ML model swap (Phase 2) does not require any change to the LLM layer — it only changes how the bucket is computed upstream
