# Architecture

Deep-dive on how the system fits together. For the executive summary, see [README.md](./README.md). For decisions and tradeoffs, see [ADRs/](./ADRs/).

## System map

```
┌──────────────── data plane ──────────────────┐    ┌────── compute plane ─────┐    ┌──── interface plane ────┐
│                                              │    │                          │    │                         │
│  yfinance ─┐                                 │    │  GitHub Actions cron     │    │  Telegram Bot           │
│  Finnhub ──┤                                 │    │   ├─ universe-scan-4h    │───▶│   (push alerts)         │
│  EDGAR ────┼───▶ Supabase Postgres           │◀───│   ├─ nightly-tier1       │    │                         │
│  Quiver ───┤      ├─ tickers, prices         │    │   ├─ weekly-digest       │    │  Next.js dashboard      │
│  FMP (P2) ─┤      ├─ fundamentals, factors   │    │   └─ refresh-universe    │    │   ├─ holdings/watchlist │
│  GDELT ────┤      ├─ events, anomalies       │    │                          │    │   ├─ thesis viewer      │
│  Reddit ───┘      ├─ theses (versioned)      │    │  Backend (Python)        │    │   ├─ event timeline     │
│                   ├─ alerts_sent             │    │   ├─ data ingestion      │    │   ├─ alerts history     │
│                   ├─ user_profiles + history │    │   ├─ factor engine       │    │   ├─ universe explorer  │
│                   ├─ llm_costs               │    │   ├─ event detection     │    │   ├─ profile chat       │
│                   ├─ job_runs                │    │   ├─ anomaly scanner     │    │   └─ scenarios (P2)     │
│                   ├─ shadow_mode_runs        │    │   ├─ thesis generator    │    │                         │
│                   └─ pgvector (P2 RAG)       │    │   ├─ alert pipeline      │    │  FastAPI HTTP API       │
│                                              │    │   └─ shadow validator    │    │   (read + chat + admin) │
└──────────────────────────────────────────────┘    │                          │    │                         │
                                                    │  Anthropic API           │    │                         │
                                                    │   ├─ Haiku 4.5 (triage)  │    │                         │
                                                    │   ├─ Sonnet 4.6 (thesis) │    │                         │
                                                    │   └─ Opus 4.7 (deep)     │    │                         │
                                                    │   prompt cache + Batch   │    │                         │
                                                    └──────────────────────────┘    └─────────────────────────┘
```

## Three-tier monitoring

The defining architectural choice. Cheap monitoring everywhere, expensive analysis only when warranted. See [ADR 003](./ADRs/003-three-tier-monitoring.md).

### Tier 3 — Universe (~3000 names)

- 4-hourly cron during US market hours (13:00, 17:00, 21:00, 01:00 UTC = 9am, 1pm, 5pm, 9pm ET)
- Pulls EOD price/volume from yfinance batched, news count from Finnhub, recent filings from EDGAR
- Computes rolling z-scores against per-ticker 60-day baselines
- **Zero LLM cost.** Pure numerical anomaly detection.
- Anomaly types: `price_anomaly_up`, `price_anomaly_down`, `volume_anomaly`, `news_spike`, `filing_8k`
- **Promotion rule:** ≥2 distinct anomaly types within same scan → auto-promote to Tier 2 with 30-day TTL
- Stores: `anomaly_scans` table, `tier3_baselines` for incremental statistics

### Tier 2 — Watchlist (20-100 rolling)

- Generated once on tier promotion (Sonnet 4.6, no Batch — synchronous so user sees it fast)
- Refreshed only on event triggers (no scheduled runs)
- Auto-prune after `expires_at` (30 days from promotion) if no triggers fired and user hasn't engaged
- User can manually promote to Tier 1 (add as holding) or demote (`tier='dismissed'`)

### Tier 1 — Holdings (8 today, multi-account)

- Nightly thesis refresh via Anthropic Batch API (24h SLA — fine for overnight)
- Deep thesis (Opus 4.7) on event-triggered regeneration
- All event triggers active including drift and rebalance window
- Multi-account aware via `account_id`; cross-account exposure aggregated in dashboard

## Recommendation engine: factor model decides, LLM explains

The system separates **decision** from **synthesis**. See [ADR 010](./ADRs/010-llm-as-synthesis-not-decision.md).

### Layer 1: factor computation

For each ticker, compute six factor groups (all sector-adjusted percentiles, winsorized 1/99, z-scored within sector):

| Group | Inputs |
|---|---|
| Value | P/E, P/S, P/B, EV/EBITDA, FCF yield |
| Quality | ROE, ROA, gross margin, gross margin trend (3yr), debt/equity, interest coverage |
| Growth | revenue TTM, revenue 3yr CAGR, EPS growth, FCF growth |
| Momentum | 12-1 month return, price vs 200-day MA, 6-month return |
| Sentiment | analyst FY1 EPS revisions 90d, PT consensus change, short interest trend |
| Technical | RSI(14), distance from 52w high/low, Bollinger band position |

### Layer 2: composite score → recommendation bucket

Composite = weighted sum of group z-scores. Weights live in `factor_weight_versions` table (versioned, swappable). v0 weights are literature-informed hand-tuned; Phase 2 trains XGBoost on FMP historical data with walk-forward validation.

Bucket assignment is purely a function of `composite_zscore` and (for ADD/TRIM) whether the user holds the position. See [docs/recommendation-bucketing.md](./docs/recommendation-bucketing.md).

### Layer 3: LLM synthesis

The LLM **does not** override the bucket. It writes the narrative explaining why the factors look the way they do, adds qualitative context the model can't see (regulatory shifts, narrative changes, leadership transitions), and **explicitly flags disagreement** when it believes the model is wrong. The disagreement signal — when quant and qual diverge — is itself a useful output.

## Event-driven thesis regeneration

Theses regenerate on **events**, not schedules. See [ADR 004](./ADRs/004-event-driven-thesis-regeneration.md). Triggers:

| Trigger | Source |
|---|---|
| New 10-Q or 10-K | EDGAR |
| Material 8-K (items 1.01, 1.02, 2.01, 2.02, 2.05, 4.01, 5.02, 8.01) | EDGAR |
| Earnings beat/miss vs guidance | yfinance + FMP |
| Analyst rating change with PT move >15% | Finnhub |
| Single-day stock move >15% | yfinance |
| Insider C-suite sale >5% of holdings | EDGAR Form 4 |
| Congressional trade on ticker | Quiver (P1.5) |
| Position drift >5pp from target weight | computed |
| Rebalance window open | calendar |
| User-initiated regeneration | dashboard |
| **Floor:** 90 days since last regeneration | catches slow drift |

Between regenerations, the thesis is stable. The dashboard surfaces "last updated [date], no material events since" — useful info, not stale data.

## Event clustering and dedup

Multiple events on the same ticker on the same day usually share a cause (e.g., 8-K filing + price spike + news article + analyst note all reflect one announcement). The system clusters them:

1. Events bucket into `(ticker, date)` clusters
2. A `cluster_id` is assigned and the highest-materiality event becomes the primary
3. The LLM infers a `likely_driver` ("Golden Dome contract announcement")
4. **One alert per cluster.** Subsequent same-day events on the same ticker append to the cluster, do not re-alert.
5. Same-ticker re-alerts within 3 days are suppressed unless the **set of event types** has changed
6. Recommendation changes always alert, regardless of suppression

Schema: `events.cluster_id` → `event_clusters`; uniqueness on `alerts_sent (user_id, ticker, alert_date)`.

## Shadow-mode validation (pre-launch gate)

The user explicitly required v0 hand-tuned weights to demonstrate directional alpha before live alerts ship. See [ADR 005](./ADRs/005-shadow-mode-validation.md).

1. Backfill: monthly factor scores for the universe from Jan 2024 → present
2. For each historical recommendation, compute actual forward 30/60/90/180-day returns vs sector ETF
3. Aggregate by bucket: BUY should beat sector on average, AVOID should trail
4. Pass criteria: BUY positive alpha at 30d AND 90d; AVOID negative alpha at 30d AND 90d
5. Failures documented in `FAILURES.md`, weights tuned, repeat until pass

Shadow data persists in `shadow_mode_runs` and is the comparison baseline when the ML model ships in Phase 2.

## Cost engineering

Designed to keep monthly LLM cost under $30 in v0:

- **Prompt caching** on system prompt (5-min TTL refresh per run) and per-ticker context (refreshes weekly when fundamentals update). ~90% off cached input tokens.
- **Batch API** for nightly Tier 1 thesis runs. ~50% off, 24h SLA acceptable for overnight job.
- **Model routing:** Haiku 4.5 for triage/classification, Sonnet 4.6 standard, Opus 4.7 only for deep theses on events and weekly digest.
- **Anomaly-trigger content fetch** (Phase 2): cheap signals continuously, expensive content fetch only on confirmed anomaly. See [ADR 007](./ADRs/007-anomaly-trigger-content-fetch.md).
- **Cost tracking on every call** to `llm_costs`. Daily dashboard with hard limit (env var) for runaway protection.

## Multi-account from day one

Every relevant table has `account_id` from migration `0001`. See [ADR 006](./ADRs/006-multi-account-from-day-one.md). Implications:

- Position drift is computed per account against per-account target weights
- Sector exposure is per-account and aggregated cross-account
- Tax-lot awareness (Phase 2) is account-scoped (Roth has no harvest, taxable does)
- Same ticker can be held in multiple accounts at different sizes with different theses (rare but supported)

## Observability and evals

Two artifacts non-negotiable from day one:

1. **`llm_costs` table** logs every call with model, tokens, cost, purpose, latency. Daily query produces cost dashboard.
2. **Eval harness** (`backend/tests/evals/`) runs a 40+ case gold set on every prompt version change. Blocks deploy on regression. Cases cover citation correctness, hallucination, recommendation appropriateness, and disagreement-flagging behavior.

Production tracing: Logfire (Pydantic-native, simpler than LangSmith for Python-first stacks). See [ADR 011 — TBD] when Logfire is wired in.

## What's deliberately not in v0

- Social sentiment ingestion (Phase 2; price/volume/news catches narrative-driven moves with 24-48h lag, acceptable for v0)
- ML-trained factor weights (Phase 2)
- RAG over filing corpus (Phase 2; v0 retrieves filings synchronously per thesis call)
- Short and options recommendations (Phase 3)
- International equities, crypto, real estate (Phase 4)

See [ROADMAP.md](./ROADMAP.md) for the full arc.
