# ADR 004 — Event-driven thesis regeneration, not scheduled

**Status:** Accepted
**Date:** 2026-05-11

## Context
The naive cadence is "regenerate every thesis nightly." With 8 holdings + ~50 watchlist on Sonnet via Batch, that's affordable (~$15/mo). But it produces near-identical output most nights — fundamentals don't change daily, narrative doesn't change daily, factor scores barely move day-over-day. The output is noise that erodes signal value.

## Decision
Theses regenerate on **material events** plus a **90-day floor**. Specific triggers:

| Trigger | Source |
|---|---|
| New 10-Q or 10-K | EDGAR |
| Material 8-K (item types 1.01, 1.02, 2.01, 2.02, 2.05, 4.01, 5.02, 8.01) | EDGAR |
| Earnings beat/miss vs guidance | yfinance + FMP |
| Analyst rating change with PT move >15% | Finnhub |
| Single-day stock move >15% | yfinance |
| Insider C-suite sale >5% of holdings | EDGAR Form 4 |
| Congressional trade on ticker | Quiver (P1.5+) |
| Position drift >5pp from target weight | computed |
| Rebalance window open | calendar |
| User-initiated regeneration | dashboard "Regenerate" button |
| 90 days since last regeneration | catches slow drift |

The Tier 1 nightly job runs to **check for triggers** and **regenerate only triggered theses**. If nothing fires, the job runs cheap (no LLM calls).

## Rationale
- Theses become signal: "the thesis updated" means something happened
- Cost savings — most nights the LLM does no work
- The dashboard surface "last updated [date], no material events since" is informative, not a defect
- The 90-day floor protects against a slow-drift scenario (gradual erosion of fundamentals with no single triggering event)
- The user can always force regeneration from the dashboard

## Consequences
- The trigger detector becomes a critical component — false negatives mean stale theses
- Trigger materiality scoring must be tuned (`events.materiality_score`) — start conservative, refine based on observed false positives/negatives
- Recommendation changes always alert, even if no thesis regeneration occurred (the factor score moved buckets but the underlying narrative didn't) — handled in `events.recommendation_change`
