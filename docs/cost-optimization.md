# Cost optimization

How the system stays affordable. Target monthly LLM cost: under $30 in v0, under $80 in Phase 2.

## Levers

### 1. Prompt caching

Anthropic's prompt cache offers ~90% off cached input tokens with a 5-minute TTL. The savings compound when the same prefix is reused across many calls.

Pattern for thesis generation:
```
[CACHE BREAKPOINT 1] system prompt (~1.5K tokens) — cached forever within a process
[CACHE BREAKPOINT 2] per-ticker static context (~3-8K tokens) — cached for a week
[NO CACHE] dynamic context (factor scores, recent events) — refreshes per call
[NO CACHE] task instructions
```

For a Tier 1 nightly run with 8 holdings, the system prompt is cached on the first call and hit on the next 7 (~90% off on the cached portion). Per-ticker static context is cached weekly so most weeks the second cache breakpoint hits as well.

### 2. Batch API

Anthropic's Batch API provides 50% off in exchange for a 24-hour SLA. Used for:
- Tier 1 nightly thesis refresh (acceptable to wait until morning)
- Universe-wide weekly fundamentals re-classification (Phase 2)
- Backfill operations (Phase 2 ML training data prep)

Not used for:
- Tier 2 thesis on promotion (user is waiting in dashboard)
- Event-triggered Tier 1 deep thesis (user wants to see it now)
- Dashboard chat (interactive)
- Telegram alerts (synchronous)

### 3. Model routing

The cheapest model that can do the job. See [prompt-engineering.md](./prompt-engineering.md) routing table.

Rough cost per 1M tokens (input/output, no caching, list price as of writing):
- Haiku 4.5: $1 / $5
- Sonnet 4.6: $3 / $15
- Opus 4.7: $15 / $75

Caching reduces input cost ~10x. Batch reduces both ~2x.

### 4. Anomaly-trigger architecture

See [ADR 007](../ADRs/007-anomaly-trigger-content-fetch.md). Free signals across the universe; pay for content fetch only on confirmed anomaly. Applies to:
- News article body fetch (cheap signal: Finnhub article count)
- Reddit / Twitter content fetch (Phase 2; cheap signal: ApeWisdom mention count)
- Filing full-text retrieval (cheap signal: filing existence; full text only on material 8-K item types or scheduled 10-Q/K)

### 5. Event-driven regeneration

See [ADR 004](../ADRs/004-event-driven-thesis-regeneration.md). Theses regenerate on events, not nightly. Most nights, the LLM does no work for most tickers.

## Monitoring

Every LLM call writes to `llm_costs`:
```sql
CREATE TABLE llm_costs (
  occurred_at TIMESTAMPTZ,
  purpose TEXT,        -- e.g., 'tier1_nightly_thesis', 'event_triggered_deep'
  ticker TEXT,
  model TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  cached_input_tokens INTEGER,
  cost_usd DECIMAL,
  batch_api BOOLEAN,
  latency_ms INTEGER,
  metadata JSONB
);
```

Daily cost query:
```sql
SELECT
  date_trunc('day', occurred_at) as day,
  model,
  purpose,
  SUM(cost_usd) as cost,
  COUNT(*) as calls,
  AVG(latency_ms) as avg_latency
FROM llm_costs
WHERE occurred_at >= now() - interval '7 days'
GROUP BY 1, 2, 3
ORDER BY 1 DESC, 4 DESC;
```

## Hard limits

`.env` exposes:
- `DAILY_LLM_COST_ALERT_USD=5.00` — soft alert when day's spend exceeds
- `DAILY_LLM_COST_HARD_LIMIT_USD=20.00` — hard stop, no further LLM calls until manually reset

The LLM client checks the day's running cost before each call and refuses if over the hard limit.

## Phase 1 cost projection

| Component | Volume | Model | Caching | Batch | Est /mo |
|---|---|---|---|---|---|
| Tier 1 nightly | 8 holdings × 30 nights × ~30% trigger rate | Sonnet 4.6 | yes | yes | ~$3 |
| Tier 1 event-triggered | ~5 events/mo, deep thesis | Opus 4.7 | yes | no | ~$5 |
| Tier 2 promotion thesis | ~5 promotions/mo | Sonnet 4.6 | yes | no | ~$1 |
| Weekly digest | 4/mo, broad context | Opus 4.7 | yes | no | ~$3 |
| Dashboard chat | ~50 messages/day | Sonnet 4.6 | yes | no | ~$8 |
| Eval gold set runs | per prompt change, ~10/mo | Sonnet 4.6 | yes | no | ~$2 |
| News classification | ~1000/mo | Haiku 4.5 | yes | no | ~$0.50 |
| Headroom | retries, ad-hoc | various | | | ~$5 |
| **Total v0** | | | | | **~$25-30/mo** |

## Phase 2 additions

| Component | Est /mo |
|---|---|
| RAG embedding generation (one-time cost when filings are added) | ~$5 amortized |
| Anthropic Contextual Retrieval (Haiku per chunk) | ~$8 amortized |
| Social narrative take clustering (Haiku, anomaly-triggered) | ~$10 |
| ML model evaluation (LLM scoring of model output quality) | ~$5 |
| **Phase 2 incremental** | **~$30** |
| **Phase 2 total** | **~$55-65/mo** |
