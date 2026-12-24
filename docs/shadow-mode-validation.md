# Shadow-mode validation

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

The pre-launch gate that proves v0 hand-tuned factor weights produce directional alpha. See [ADR 005](../ADRs/005-shadow-mode-validation.md) for decision rationale.

## Procedure

1. **Backfill prices and fundamentals** for the universe across the validation window (default Jan 2024 → present, ~17 months at time of writing). Stored in `prices_daily` and `fundamentals`.

2. **Compute monthly factor scores** for each ticker on the first trading day of each month using the active `factor_weight_versions` row. Each computation produces a row in `shadow_mode_runs` with the recommendation bucket, composite z-score, and the factor model version.

3. **Compute forward returns** at 30, 60, 90, 180 days for each shadow recommendation. Compare against sector ETF return over the same window. Store as `actual_return_*` and `sector_return_*` in `shadow_mode_runs`.

4. **Aggregate by bucket** across the validation window:
   - Average alpha (return - sector return) per horizon
   - Hit rate (% of recommendations with positive alpha)
   - Sample size

5. **Pass criteria**:
   - BUY bucket: average alpha > 0 at both 30d and 90d horizons
   - AVOID bucket: average alpha < 0 at both 30d and 90d horizons
   - Sample size ≥ 30 in each bucket (otherwise inconclusive)

6. **If pass**: ship. v0 weights become live in `factor_weight_versions.is_active = true`.

7. **If fail**: tune weights, document attempt and reasoning in `FAILURES.md`, repeat.

## Sector ETF mapping

For sector return comparison:

| Sector | ETF |
|---|---|
| Information Technology | XLK |
| Communication Services | XLC |
| Consumer Discretionary | XLY |
| Consumer Staples | XLP |
| Energy | XLE |
| Financials | XLF |
| Health Care | XLV |
| Industrials | XLI |
| Materials | XLB |
| Real Estate | XLRE |
| Utilities | XLU |

For tickers not cleanly in one sector (multi-segment companies), the mapping uses GICS primary sector. This mapping lives in `backend/src/portfolio_intel/utils/sectors.py`.

## Tuning if validation fails

Possible interventions in order of preference:
1. **Re-weight groups**: shift weight from underperforming groups to outperforming ones
2. **Re-weight sub-factors within a group**: e.g., reduce P/B weight, increase FCF yield weight if the group's P/B factor is dragging it down
3. **Remove sub-factors**: if a sub-factor consistently inverts (high z-score predicts negative forward returns), remove it and re-test
4. **Add sub-factors**: if specific data is available and theory supports it, add (e.g., insider buying as a sentiment sub-factor)

Every tuning attempt creates a new `factor_weight_versions` row. The version that passes becomes `is_active = true`. All previous attempts remain in the table for audit.

## Storage

`shadow_mode_runs` retains all backfilled recommendations indefinitely:
- ~3000 tickers × ~17 months = ~51k rows per validation
- Each row ~500 bytes = ~25MB total
- Trivial Postgres footprint

Phase 2 ML model uses the same table for A/B comparison vs v0.

## What shadow mode does not validate

- **Risk-adjusted returns.** The criterion is directional alpha at two horizons, not Sharpe ratio. A bucket with high alpha and high volatility passes; this is intentional — risk preferences belong in the user profile, not the recommendation engine
- **Long horizons (>180 days).** v0 validation horizon stops at 180 days. Phase 2 may extend
- **Regime changes.** A 17-month window is one regime. Future tuning should test across multiple regimes (rising rates, falling rates, etc.)
- **Tax efficiency.** Pre-tax returns only

## Implementation entry points

- `backend/scripts/run_shadow_validation.py` — CLI entrypoint that runs the full backfill → score → forward-return → aggregate pipeline
- `backend/src/portfolio_intel/shadow/backfill.py` — historical factor score computation
- `backend/src/portfolio_intel/shadow/validate.py` — pass/fail aggregation
- `backend/src/portfolio_intel/shadow/report.py` — produces a markdown report with bucket-level metrics for paste into FAILURES.md
