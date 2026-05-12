# ADR 006 — `account_id` on every relevant table from day one

**Status:** Accepted
**Date:** 2026-05-11

## Context
v0 has one account (Roth IRA). Phase 1.5 adds joint brokerage. Phase 3 may add additional accounts and crypto. Two paths: design single-account schema and migrate later, or design multi-account from migration `0001`.

## Decision
Every relevant table carries `account_id` from `0001_initial_schema.sql`. This includes `positions`, `theses`, `ticker_tiers`, `alerts_sent`. The dashboard supports an account selector even when only one account exists.

## Rationale
- Account-aware schemas are painful to retrofit. Adding `account_id` to a table with foreign keys, unique constraints, and indexes after data exists is a multi-step migration with downtime risk
- Multi-account is a near-certain Phase 1.5 requirement; the cost of designing for it now is one column per table
- Account-level analytics (drift, sector exposure, tax-lot awareness) require account scope from the start; bolting on later forces double-write or backfill paths
- Same ticker held in multiple accounts at different sizes with different theses is a real (rare) case the design supports cleanly

## Consequences
- All queries must filter by `(user_id, account_id)` — slightly more verbose
- Default account creation flow needed at user signup (Roth gets created automatically for the v0 user)
- Cross-account aggregation queries are explicit (UNION or aggregation across `account_id`) rather than implicit
- Dashboard navigation has account selector even in v0 single-account state — fine, makes UX consistent
