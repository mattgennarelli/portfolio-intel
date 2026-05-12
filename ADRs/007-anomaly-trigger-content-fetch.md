# ADR 007 — Anomaly-trigger architecture for expensive content fetch

**Status:** Accepted
**Date:** 2026-05-11
**Status note:** Decision applies primarily to Phase 2 social narrative discovery; Phase 1 already follows the same pattern with news content fetch.

## Context
True social narrative discovery requires content fetch (tweets, Reddit threads, YouTube transcripts). At universe scale (~3000 tickers continuously monitored), continuous content fetch is cost-prohibitive — TwitterAPI.io is pay-as-you-go ~$0.15/1000 tweets, and useful coverage requires hundreds per ticker per day.

## Decision
Two-phase architecture:

1. **Continuous cheap signals across the universe.** Free or near-free per-ticker mention-volume signals: ApeWisdom (Reddit aggregation, free), GDELT mention count (free), pytrends Google Trends (free), Finnhub news count (free). All deterministic, no LLM.
2. **Triggered expensive fetch on confirmed anomaly.** When a ticker's mention-volume z-score exceeds threshold (e.g., >3σ on 90-day per-ticker baseline), fetch content (TwitterAPI.io for tweets, PRAW for Reddit content, YouTube transcripts) and analyze with Haiku 4.5.

The same architecture applies to Phase 1 news: the universe scan tracks news count cheaply, but news article content is fetched only for tickers in Tier 2 or Tier 1, or when an anomaly fires.

## Rationale
- Cost grows with what's interesting, not with universe size
- Most tickers are quiet most of the time; spending money on quiet tickers is waste
- The architecture is composable: same trigger pattern works for any expensive content source (podcasts, Substack, Discord)
- Mention-volume z-score is a strong leading indicator — narrative-driven moves typically show 24-48h of volume buildup before price reaction

## Consequences
- Per-ticker baseline statistics must be maintained continuously (`tier3_baselines` for price/volume, separate baseline tables for social signals in Phase 2)
- Threshold tuning is an ongoing operational concern — start conservative (z>3) and adjust based on false-positive rate
- Some narrative moves are missed (rapid spikes that don't accumulate in the cheap signal first) — accepted; recall is not the goal, signal quality is
- The two-phase pattern is documented in [docs/anomaly-detection.md](../docs/anomaly-detection.md) for replication across new data sources
