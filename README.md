# Portfolio Intel

A personal investment intelligence platform built from primitives (Claude Agent SDK + custom data clients) — chose not to use LangGraph to avoid framework lock-in and keep prompt control direct. Features autonomous universe scanning across ~3000 US equities, statistically-grounded recommendations from a multi-factor engine (Phase 2: XGBoost-trained on 5 years of historical fundamentals with walk-forward validation), LLM theses that cite headlines and filing links (the model does not read filing text) and flag when they would pick a different rating, anomaly-trigger architecture for narrative discovery, multi-account aware position tracking, and a conversational profile management interface.

Production infrastructure: gold-set eval harness blocking deploys on regression, prompt caching + Batch API architecture (designed for ~85% cost reduction on nightly runs), Logfire observability on every LLM call, ADRs for non-obvious decisions, public [FAILURES.md](./FAILURES.md) log of every production issue encountered and resolved.

**Stack:** Python + FastAPI + Pydantic backend, Next.js + Vercel AI SDK frontend, Supabase Postgres + pgvector, GitHub Actions cron, Telegram Bot API alerts, Claude Opus 4.7 + Sonnet 4.6 + Haiku 4.5 with cost-aware model routing.

---

## Why this exists

Anthropic launched Claude for Financial Services in May 2026 targeting institutional buyers (Goldman, JPM, Citi, AIG). Consumer products like Fiscal.ai (formerly Finchat) are reactive chatbots over financial data — you ask, they answer. No retail product currently offers **autonomous push-based, source-linked thesis maintenance with anomaly-triggered narrative discovery and conversational profile management**. This system fills that gap.

Built as:
1. A personal portfolio management tool
2. A production-grade reference implementation of LLM application engineering
3. Optionality for a future prosumer SaaS product

## Architecture in one diagram

```
                      ┌─────────────────────────────────────────┐
                      │  TIER 3: Universe (~3000 names)         │
                      │  4-hourly anomaly scan, $0/LLM          │
                      │  z-score on price, volume, news count   │
                      └────────────────┬────────────────────────┘
                                       │ promote on ≥2 signals
                                       ▼
                      ┌─────────────────────────────────────────┐
                      │  TIER 2: Watchlist (20-100 rolling)     │
                      │  Standard thesis on entry (Sonnet)      │
                      │  Refresh on material events             │
                      │  Auto-prune at 30d no-trigger           │
                      └────────────────┬────────────────────────┘
                                       │ user adds to holdings
                                       ▼
                      ┌─────────────────────────────────────────┐
                      │  TIER 1: Holdings (multi-account)       │
                      │  Nightly thesis refresh (Sonnet, Batch) │
                      │  Deep thesis on events (Opus)           │
                      │  Drift, rebalance, all event triggers   │
                      └────────────────┬────────────────────────┘
                                       │
                ┌──────────────────────┼──────────────────────┐
                ▼                      ▼                      ▼
       ┌────────────────┐    ┌──────────────────┐    ┌─────────────────┐
       │ Factor Engine  │    │ Event Detection  │    │ LLM Synthesis   │
       │ (decides rec)  │    │ (triggers regen) │    │ (writes thesis) │
       │                │    │                  │    │                 │
       │ V/Q/G/M/S/T    │    │ Filings, earn,   │    │ Bull/bear,      │
       │ Composite z    │    │ analyst, price,  │    │ break conds,    │
       │ Bucket assign  │    │ insider, drift   │    │ disagreement,   │
       │ Hand-tune→ML   │    │ Cluster & dedup  │    │ citations       │
       └────────────────┘    └──────────────────┘    └─────────────────┘
                │                       │                      │
                └───────────────────────┼──────────────────────┘
                                        ▼
                              ┌──────────────────┐
                              │ Alerts (Telegram)│
                              │ + Dashboard      │
                              │ (Next.js + chat) │
                              └──────────────────┘
```

Theses are written from factor scores, news headlines and filing metadata (form type, date, link). The model does not read filing text.

Full architecture: [ARCHITECTURE.md](./ARCHITECTURE.md). Phase plan: [ROADMAP.md](./ROADMAP.md). Decision history: [ADRs/](./ADRs/).

## Key design decisions

| Decision | Rationale | ADR |
|---|---|---|
| Claude Agent SDK + direct MCP, no LangGraph | Avoid framework abstraction tax; FDE patterns favor primitives | [001](./ADRs/001-claude-agent-sdk-over-langgraph.md) |
| Hand-tuned factor weights in v0, XGBoost in Phase 2 | Ship fast with literature-informed weights; replace once shadow-mode-validated | [002](./ADRs/002-factor-engine-hand-tuned-v0-ml-v1.md) |
| Three-tier monitoring (universe → watchlist → holdings) | Reject the "babysitter" pattern of only watching what you own | [003](./ADRs/003-three-tier-monitoring.md) |
| Event-driven thesis regeneration, not scheduled | Most weekly regenerations produce identical output; waste | [004](./ADRs/004-event-driven-thesis-regeneration.md) |
| Shadow-mode validation before live alerts | v0 weights must show directional alpha vs sector before being trusted | [005](./ADRs/005-shadow-mode-validation.md) |
| `account_id` on every table from day one | Multi-account is a schema decision, not a feature flag | [006](./ADRs/006-multi-account-from-day-one.md) |
| Anomaly-trigger → expensive content fetch | Free signals everywhere; pay only when something is happening | [007](./ADRs/007-anomaly-trigger-content-fetch.md) |
| Supabase + pgvector, not Pinecone | Single Postgres, halfvec is 75% cheaper, free tier covers v0 | [008](./ADRs/008-supabase-pgvector-over-pinecone.md) |
| Direct Telegram bot (no MCP for outbound) | One-way alerts don't need MCP abstraction | [009](./ADRs/009-direct-telegram-bot-no-mcp.md) |
| LLM is synthesis layer, not decision layer | Factor model decides; LLM explains and flags disagreement | [010](./ADRs/010-llm-as-synthesis-not-decision.md) |

## Cost model

| Phase | Components | Estimated monthly cost |
|---|---|---|
| Phase 1 (v0) | Single account, hand-tuned weights, no social, free data tiers | $15-65 |
| Phase 2 | ML model trained + RAG over filings + anomaly-triggered social | $50-110 |
| Phase 3 | Multi-account + advanced strategies + broader monitoring | $80-150 |

LLM-cost breakdown:
- **Tier 1 nightly thesis** (8 holdings): Sonnet 4.6 via Batch API, prompt caching on system prompt + per-ticker context → ~$0.05/ticker → ~$0.40/night → ~$12/mo
- **Tier 2 watchlist thesis** (event-triggered, ~5/week): Sonnet 4.6 standard, cached system prompt → ~$0.10/ticker → ~$2/mo
- **Universe Tier 3 scan**: zero LLM cost, deterministic only
- **Weekly digest**: Opus 4.7, single call with broad context → ~$0.30/week → ~$1.50/mo
- **Dashboard chat (interactive)**: Sonnet 4.6 with caching, ~50 messages/day estimated → ~$5-15/mo
- **Headroom for evals, retries, ad-hoc**: ~$10/mo

## Quickstart

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env.example ../.env  # fill in keys
psql $DATABASE_URL -f src/portfolio_intel/db/migrations/0001_initial_schema.sql
python scripts/seed_universe.py
python scripts/backfill_prices.py
pytest

# Frontend
cd ../frontend
npm install
cp .env.example .env.local  # fill in
npm run dev
```

Detailed setup: [docs/deployment.md](./docs/deployment.md).

## What this is NOT

- **Investment advice.** The MIT license disclaimer applies. Recommendations are quantitatively derived and can be wrong.
- **A backtest framework.** Shadow mode validates directional correctness only; this is not a research platform.
- **A broker integration.** Position state is manually entered or imported; the system does not place trades.
- **Production-secure for arbitrary users.** Multi-tenant hardening (Supabase RLS) is in Phase 3 scope. v0 is single-user.

## Status

| Component | State |
|---|---|
| Project scaffolding + docs | Built |
| Database schema | Built |
| Data clients (yfinance, EDGAR, Finnhub) | Built |
| Factor engine | Built |
| Recommendation bucketing | Built |
| Shadow-mode validation | Built (harness; needs real run to validate) |
| Event detection | Built |
| Anomaly scanner | Built |
| Alert system (Telegram) | Built |
| LLM synthesis (Claude wrapper, prompts, schema) | Built |
| Eval harness | Built |
| Frontend dashboard | Scaffolded |
| GitHub Actions jobs | Built |
| Live deployment | Pending user setup (Supabase project, Vercel link, Telegram bot, API keys) |

## License

MIT — see [LICENSE](./LICENSE).
