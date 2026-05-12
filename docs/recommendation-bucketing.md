# Recommendation bucketing

How `composite_zscore` becomes a recommendation bucket. See [factor-methodology.md](./factor-methodology.md) for how the composite is computed.

## Buckets

| Bucket | Composite z-score | Position state | Confidence floor |
|---|---|---|---|
| `STRONG_BUY` | > +1.5 | not held | high |
| `BUY` | +0.75 to +1.5 | not held | medium |
| `ADD` | +0.25 to +0.75 | held, below target weight | medium |
| `HOLD` | -0.25 to +0.25 | held, near target | low |
| `TRIM` | -0.75 to -0.25 | held, above target weight | medium |
| `SELL` | -1.5 to -0.75 | held | medium |
| `STRONG_SELL` | < -1.5 | held | high |
| `AVOID` | < -0.75 | not held | medium |
| `WATCH` | any | promoted to Tier 2 by anomaly, not yet scored | n/a |
| `SHORT_CANDIDATE` | < -1.5 with borrow analysis (Phase 3) | not held | high |
| `HEDGE_CANDIDATE` | (Phase 3) | held, sector concentration high | medium |
| `OPTIONS_CANDIDATE` | (Phase 3) | flag for options strategy review | medium |

## Position-state dependency

ADD and TRIM buckets depend on whether the user holds the position. The same composite z-score of +0.5 yields:
- BUY if not held (open a new position)
- ADD if held below target weight
- HOLD if held near target weight (the buy thesis is already reflected in the position)

This is computed at recommendation time using `positions.shares × prices_daily.close` ÷ account total equity vs `positions.target_weight_pct`.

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
