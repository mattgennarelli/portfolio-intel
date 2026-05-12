# ADR 005 — Shadow-mode validation before live alerts

**Status:** Accepted
**Date:** 2026-05-11

## Context
v0 ships with hand-tuned factor weights informed by published academic literature. "Informed by literature" is not the same as "validated to work in this implementation, on this universe, at this time." The user explicitly required directional validation before trusting the system.

## Decision
Before live alerts ship, run a shadow-mode backtest:

1. Backfill monthly factor scores for the universe from Jan 2024 → present using the v0 weights
2. For each historical recommendation, compute actual forward 30/60/90/180-day returns vs sector ETF
3. Aggregate by recommendation bucket
4. Pass criteria: BUY bucket has positive return alpha vs sector at 30d AND 90d; AVOID bucket has negative alpha at 30d AND 90d
5. If the run fails, tune weights, document attempt and reasoning in `FAILURES.md`, repeat

Shadow runs persist permanently in `shadow_mode_runs` and become the baseline for A/B comparison when Phase 2 ML model ships.

## Rationale
- v0 weights are priors, not truth. Empirical validation is required before the system can claim to make recommendations
- Documented tuning in `FAILURES.md` becomes a recruitable artifact (shows reasoning under failure)
- Storing shadow data permanently means Phase 2 ML model gets compared apples-to-apples vs v0
- Pass criteria is conservative — directional alpha at two horizons, not p-value or Sharpe ratio
- The user vetoed shipping unvalidated recommendations explicitly

## Consequences
- Phase 1 has a gate before live deployment — the gate is real, not theater
- If v0 weights cannot be tuned to pass, we do not ship recommendations until Phase 2 ML resolves it (acceptable; the rest of the system — events, alerts, dashboard — still ships)
- Shadow data adds storage cost (~3000 tickers × 30 months × 4 horizons = ~360k rows) — trivial for Postgres
- Sector ETF mapping must be maintained (`sector → ETF`) for return comparison
