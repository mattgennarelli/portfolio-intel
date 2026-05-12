# Multi-account architecture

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

Each user can have multiple accounts. v0 has one (Roth IRA). Phase 1.5 adds joint brokerage. Phase 3+ may add crypto on Robinhood, additional retirement, etc.

## What lives at the account level

| Concept | Account-scoped? | Why |
|---|---|---|
| Positions | Yes | A position exists in a specific account |
| Theses | Yes | Same ticker can have different theses across accounts (rare but possible — different time horizons in retirement vs taxable) |
| Ticker tiers | Yes | A ticker held in Roth (Tier 1) might be only watchlist in joint (Tier 2) |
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

`positions.target_weight_pct` is set per account. The sum across positions in an account should equal 100% (or less, with cash as the remainder). Drift is computed:

```
current_weight_pct = (shares × current_price) / account_total_equity × 100
drift_pp = current_weight_pct - target_weight_pct
```

A `drift_alert` event fires when `|drift_pp| > 5`.

## Cross-account aggregation

The dashboard's "All accounts" view aggregates across `account_id`:
- Total portfolio value
- Cross-account sector exposure (e.g., user is 30% AI infrastructure across Roth + joint)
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
- Default Roth IRA account auto-created at user signup
- Account name: "Roth IRA"
- Rebalance cadence: annual

Phase 1.5:
- User adds joint brokerage via dashboard "Add account" flow
- Specify name, type, cadence, target asset allocation
- Manually enter positions (CSV import in Phase 1.5, broker API integration in Phase 3+)

## Why not retrofit later?

See [ADR 006](../ADRs/006-multi-account-from-day-one.md). Adding `account_id` to existing tables with foreign keys, unique constraints, and existing data is a multi-step migration with downtime risk. The cost of designing for it now is one column per table — trivial.
