# ADR 003 — Three-tier universe monitoring with promotion logic

**Status:** Accepted
**Date:** 2026-05-11

## Context
Naive design: monitor only the user's holdings (the "babysitter" pattern). Problem: this pattern can never surface a buy candidate the user doesn't already own. The user wants the system to **discover** opportunities, not just maintain existing positions.

Alternative: monitor every ticker the same way. Problem: ~3000 tickers × deep monitoring (LLM theses, event tracking, narrative analysis) = thousands of dollars per month. Most tickers are quiet most of the time.

## Decision
Three tiers with explicit promotion rules:

| Tier | Population | Cost profile | Refresh cadence |
|---|---|---|---|
| 3 — Universe | ~3000 names | Numerical signals only, $0 LLM | 4-hourly anomaly scan |
| 2 — Watchlist | 20-100 rolling | Sonnet thesis on entry, refresh on events | Event-driven |
| 1 — Holdings | User's actual positions | Deep thesis on events (Opus), nightly refresh (Sonnet Batch) | Nightly + event-driven |

Tier 3 → Tier 2 promotion fires automatically when a ticker accumulates ≥2 distinct anomaly types in one scan (e.g., `price_anomaly_up` + `volume_anomaly`, or `news_spike` + `filing_8k`). The promoted ticker carries `expires_at = now() + 30 days` and is auto-pruned if no further triggers fire and the user doesn't engage.

## Rationale
- Cheap signals scale across 3000 names; expensive analysis scales only across what's interesting today
- Promotion rule is auditable in the database (`anomaly_scans`, `ticker_tiers.promoted_reason`)
- 30-day TTL prevents Tier 2 bloat; user engagement extends or promotes to Tier 1
- Recovers the discovery property the babysitter pattern lacks
- Decouples "what to monitor cheaply" from "what to think deeply about" — the central cost-engineering decision

## Consequences
- Tier 3 baselines (`tier3_baselines` table) must be maintained continuously; without them, anomaly z-scores are meaningless
- Universe drift: tickers appear (IPOs) and disappear (delistings) — needs a weekly refresh job
- Anomaly thresholds are guesses on day one. Need real production data to tune. Documented in `docs/anomaly-detection.md`.
- The user can still manually add tickers to Tier 2 or Tier 1 — the automation is additive, not exclusive
