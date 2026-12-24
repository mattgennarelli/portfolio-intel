# Multi-account architecture

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How accounts work, why every table has `account_id`, and what cross-account analytics look like. See [ADR 006](../ADRs/006-multi-account-from-day-one.md) for the decision rationale.

## Account types

```
account_type ENUM (
  'roth_ira',
  'traditional_ira',
  'taxable_brokerage',
  'crypto',
  'other'
)
```

Each user can have multiple accounts. v0 has one. Phase 1.5 adds a second. Phase 3+ may add more.

## What lives at the account level

| Concept | Account-scoped? | Why |
|---|---|---|
| Positions | Yes | A position exists in a specific account |
| Theses | Yes | Same ticker can have different theses across accounts (rare but possible — different time horizons in retirement vs taxable) |
| Ticker tiers | Yes | A ticker held in one account (Tier 1) might be only watchlist in another (Tier 2) |
| Alerts sent | Yes | Dedup key is `(user_id, ticker, alert_date)`, but `account_id` is recorded for filtering |
| Drift calculations | Yes | Computed against per-account target weights |
| Sector exposure | Yes (and aggregated cross-account) | Account-level shows concentration; cross-account shows total exposure |
| Tax-lot tracking (P2 taxable) | Yes | Wash sale and harvest logic require account context |
| Rebalance cadence | Yes | Different accounts may have different rebalance schedules |

## What lives at the user level

| Concept | User-scoped (not account) | Why |
|---|---|---|
| User profile | Yes | Themes, constraints, risk tolerance apply across all accounts |
| Per-ticker overrides | Yes | The user's view on a ticker is the same regardless of which account holds it |
| Telegram chat ID | Yes | One Telegram chat receives alerts for all accounts |
| Chat sessions | Yes | Conversational dashboard chat is user-level |

## Per-account target weights

`positions.target_weight_pct` is **computed** per account from the user profile + per-ticker conviction (see [ADR 011](../ADRs/011-computed-target-weights.md)). It is not user-entered. The column on `positions` is a derived cache, refreshed on each factor score recompute.

Inputs to the target weight calculation:
- `user_profiles.risk_tolerance` — widens or narrows the conviction tilt band
- `user_profiles.themes` — sector multipliers (e.g. `{"semiconductors": 1.3}`)
- `user_profiles.max_single_position_pct` — per-position cap
- `user_profiles.max_sector_pct` — per-sector cap
- `user_profiles.constraints` — exclusion list (e.g. tobacco, fossil fuels)
- `factor_scores.composite_zscore` — per-ticker conviction
- `user_ticker_overrides.position_size_override` — manual escape hatch (forced weight)

Drift is computed against the conviction-aware target:

```
current_weight_pct = (shares × current_price) / account_total_equity × 100
target_weight_pct  = compute_targets(user_profile, scored)[ticker]   # derived
drift_pp           = current_weight_pct - target_weight_pct
```

A `drift_alert` event fires when `|drift_pp| > 5`.

Because target_weight moves with conviction, a position whose composite z-score keeps rising sees its target rise with it — drift stays small even as the position grows. This is intentional: it lets winners run without false TRIM signals.

## Cross-account aggregation

The dashboard's "All accounts" view aggregates across `account_id`:
- Total portfolio value
- Cross-account sector exposure (e.g., user is 30% AI infrastructure across two accounts)
- Cross-account ticker exposure (same ticker held in two accounts)
- Cross-account correlation (positions are correlated regardless of which account holds them)

Aggregation queries use SQL `GROUP BY user_id` (no account filter) with sector/ticker rollups.

## Tax-lot awareness (Phase 2, taxable accounts)

For `account_type = 'taxable_brokerage'`:
- Lot-level tracking: each buy creates a lot with date and cost basis
- Wash sale detection: alert if SELL would trigger 30-day wash sale rule
- Harvest opportunities: alert when an unrealized loss exceeds threshold and harvest would offset gains elsewhere
- Long-term vs short-term gain tagging

Roth IRA and traditional IRA do not need tax-lot logic (no taxable events on intra-account trades).

## Account creation flow

v0:
- Default account auto-created at user signup
- Account name: "Brokerage"
- Rebalance cadence: annual

Phase 1.5:
- User adds joint brokerage via dashboard "Add account" flow
- Specify name, type, cadence, target asset allocation
- Manually enter positions (CSV import in Phase 1.5, broker API integration in Phase 3+)

## Why not retrofit later?

See [ADR 006](../ADRs/006-multi-account-from-day-one.md). Adding `account_id` to existing tables with foreign keys, unique constraints, and existing data is a multi-step migration with downtime risk. The cost of designing for it now is one column per table — trivial.
