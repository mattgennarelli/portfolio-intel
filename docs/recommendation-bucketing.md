# Recommendation bucketing

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How `composite_zscore` becomes a recommendation bucket. See [factor-methodology.md](./factor-methodology.md) for how the composite is computed and [ADR 011](../ADRs/011-computed-target-weights.md) for how target weights are derived.

## Buckets

| Bucket | Composite z-score | Position state | Confidence floor |
|---|---|---|---|
| `STRONG_BUY` | > +1.5 | not held | high |
| `BUY` | +0.75 to +1.5 | not held | medium |
| `ADD` | > +0.25 | held, current_weight < target_weight − 1pp | medium |
| `HOLD` | -0.25 to +0.25, OR overweight winner | held | low |
| `TRIM` | < -0.25 with drift ≥ 0, OR any z with current_weight > target_weight + 5pp | held | medium |
| `SELL` | -1.5 to -0.75 | held | medium |
| `STRONG_SELL` | < -1.5 | held | high |
| `AVOID` | < -0.75 | not held | medium |
| `WATCH` | any | promoted to Tier 2 by anomaly, not yet scored | n/a |
| `SHORT_CANDIDATE` | < -1.5 with borrow analysis (Phase 3) | not held | high |
| `HEDGE_CANDIDATE` | (Phase 3) | held, sector concentration high | medium |
| `OPTIONS_CANDIDATE` | (Phase 3) | flag for options strategy review | medium |

## Held-vs-not-held vocabulary

The bucket vocabulary differs for held vs not-held tickers:

- **Not held:** STRONG_BUY / BUY / HOLD / AVOID. The system is recommending whether to open a position.
- **Held:** STRONG_BUY / BUY / ADD / HOLD / TRIM / SELL / STRONG_SELL. The system is recommending what to do with the existing position.

`HOLD` is the only bucket common to both: for not-held tickers it means "watch, do not open," for held tickers it means "size is right, conviction is neutral, no action."

## Drift-aware ADD vs TRIM vs HOLD

For held positions, the choice between ADD, HOLD, and TRIM depends on **drift_pp** — the gap between current weight and computed target weight. Target weights are derived from the user profile and per-ticker conviction (see [ADR 011](../ADRs/011-computed-target-weights.md)), so they move with composite z-score over time.

```
current_weight_pct = (shares × current_price) / account_total_equity × 100
target_weight_pct  = compute_targets(user_profile, scored)[ticker]
drift_pp           = current_weight_pct - target_weight_pct
```

Logic (held branch):

| Conviction (z) | Drift_pp | Bucket | Reasoning |
|---|---|---|---|
| z > +0.75 | any | BUY | Strong positive signal; size will follow |
| z ∈ (+0.25, +0.75] | drift < −1 | ADD | Underweight a high-conviction name |
| z ∈ (+0.25, +0.75] | drift ≥ −1 | HOLD | At or above target; let the position run |
| z ∈ [−0.25, +0.25] | drift ≤ +5 | HOLD | Neutral conviction, drift within tolerance |
| z ∈ [−0.25, +0.25] | drift > +5 | TRIM | Drift exceeded cap, conviction not improving |
| z ∈ [−0.75, −0.25) | drift ≥ 0 | TRIM | Negative conviction, position at or above target |
| z ∈ [−0.75, −0.25) | drift < 0 | HOLD | Negative conviction but already underweight; wait |
| z ∈ [−1.5, −0.75) | any | SELL | Conviction has materially deteriorated |
| z < −1.5 | any | STRONG_SELL | Thesis likely broken |

**Let winners run.** A position whose conviction keeps rising sees its target rise with it (see ADR 011), so price growth tracks the new target rather than triggering TRIM. TRIM only fires when **price growth has outrun conviction** (drift > +5pp at flat z) or when **conviction has dropped while the position held** (negative z at-or-above target).

## Confidence

Confidence is derived from:
- **Magnitude** of composite z-score (extreme = high confidence)
- **Agreement across factor groups** (if 5/6 groups point the same direction, confidence is high; if 3/3 split, confidence is low)
- **Data completeness** (missing fundamentals lower confidence)
- **LLM disagreement** (if the LLM flags disagreement with the bucket, confidence is reduced one tier in the surfaced output but the original is preserved in `theses.confidence`)

Numerical confidence is stored in `theses.confidence ∈ [0, 1]` and surfaced as low/medium/high in the UI based on tertiles.

## Bucket transition triggers

A `recommendation_change` event fires when:
- Bucket changes between two consecutive factor score computations for the same ticker
- The change is at least one bucket apart (HOLD → BUY counts; HOLD → ADD does not — held vs not held is a state change, not a recommendation change)
- The new bucket has confidence ≥ medium (low-confidence flickers don't fire)

Recommendation changes always alert, even if other deduplication rules would suppress.
