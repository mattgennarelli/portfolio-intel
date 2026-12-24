# Roadmap

> **Design notes.** Parts describe planned work that is not built. The [README](./README.md) says what is.

Calendar weeks from the original spec are intentionally dropped — this is built async with no deadline. Order is the only thing that matters.

## Phase 1 — v0: Foundation + monitoring + recommendations + dashboard

The minimum that earns the right to be called a product. Single user, one account, hand-tuned factor weights, no social data, Telegram + dashboard.

**Data foundation**
- Supabase project provisioned, migrations applied
- Data clients: yfinance, Finnhub, edgartools (Quiver optional, defer to Phase 1.5)
- Universe ingestion (~3000 US-listed names from SEC company tickers JSON)
- Price/volume backfill (24 months for universe)
- Latest fundamentals ingestion

**Factor engine**
- Six factor groups (V/Q/G/M/S/T) computed per ticker
- Sector normalization, winsorization, z-scoring
- Composite score with hand-tuned literature-informed weights
- Recommendation bucket assignment
- `factor_weight_versions` table with `v0_handtuned_2026_05` as initial active version

**Shadow mode validation (gate)**
- Backfill 24 months of monthly recommendations on universe
- Forward returns 30/60/90/180d computed vs sector ETF
- Aggregate by bucket, validate directional correctness
- Tune weights and document attempts in `FAILURES.md` until pass

**Events + anomalies + alerts**
- Event detection: filings (8-K with material items, 10-Q/10-K), earnings, analyst, price/volume, insider Form 4, drift
- Tier 3 anomaly scanner with z-score thresholds against `tier3_baselines`
- Tier 3 → Tier 2 promotion on ≥2 anomaly types
- Event clustering and dedup
- Telegram bot integration with single-alert-per-ticker-per-day enforcement
- Email backup channel via Resend

**LLM synthesis**
- Anthropic client wrapper with prompt caching and Batch API integration
- Pydantic Thesis schema with strict validation
- Tier 1 nightly thesis pipeline (Sonnet 4.6 via Batch)
- Tier 2 watchlist thesis on promotion (Sonnet 4.6 sync)
- Event-triggered deep thesis (Opus 4.7)
- Cost tracking on every call

**Dashboard**
- Next.js + Supabase Auth scaffolding
- Holdings, watchlist, universe views
- Per-ticker thesis viewer with factor breakdown, citations, disagreement flag
- Event timeline
- Alert history
- Conversational profile chat (Vercel AI SDK + Anthropic, with cached system prompt)
- Settings + account management

**Observability**
- Logfire wired into LLM client
- `llm_costs`, `job_runs`, `eval_runs` tables populated
- Daily cost query + soft alert at threshold

**Evals**
- 40+ case gold set covering citation correctness, hallucination, recommendation appropriateness
- CI gate on PRs that touch `theses/prompts/` or `factors/`

**Phase 1 done = system is live, monitoring the first account, shadow-validated, alerting via Telegram, dashboard usable.**

## Phase 1.5 — Joint brokerage + Quiver

- Second account population
- Multi-account dashboard views (account selector)
- Cross-account sector exposure
- Quiver Quant Hobbyist integration (congressional trades, gov contracts)
- Tax-lot foundations for Phase 2 harvest detection

## Phase 2 — ML engine + RAG + narrative discovery

The phase that makes the platform interesting beyond a personal tool.

**ML model**
- Historical backfill: 5 years FMP fundamentals + prices for universe
- Feature engineering pipeline (deterministic, cached)
- XGBoost training with walk-forward validation (train 2020-2023, test 2024, roll forward)
- SHAP for interpretability — feeds into thesis prompt
- A/B comparison v0 hand-tuned vs ML model
- Feature flag rollover with shadow mode running on both versions in parallel

**RAG over filings**
- pgvector setup with halfvec (75% storage savings vs full vec)
- Anthropic Contextual Retrieval: prepend Haiku-generated context blurb per chunk before embedding
- Filing ingestion pipeline (chunk, contextualize, embed, store)
- Retrieval injection into thesis generation context
- Citation traceability with filing URLs and exact excerpts

**Social narrative discovery**
- Continuous cheap signals: ApeWisdom (free), GDELT mention volume (free), pytrends (free), Finnhub news count (free)
- Anomaly detection on social mention volume (z-score against per-ticker 90-day baseline)
- Triggered content fetch: TwitterAPI.io pay-as-you-go, Reddit PRAW, YouTube transcripts
- Haiku-powered take clustering: "what specific arguments are people making about $TICKER right now?"
- Narrative summary injected into thesis context
- Tier 3 → Tier 2 promotion now also fires on social anomaly

**Scenario / stress testing**
- Cross-holding correlation analysis
- Monte Carlo drawdown simulation
- Named scenarios ("AI infra -40%", "rates +200bps", "China-Taiwan escalation")
- Factor exposure dashboard
- Tax-loss harvesting alerts (taxable accounts only)

## Phase 3 — Advanced strategies + commercial readiness

**Short recommendations**
- Borrow cost integration (broker APIs or third-party aggregator)
- Squeeze risk modeling
- Short interest trend analysis
- `SHORT_CANDIDATE` bucket activated with explicit risk warnings

**Options strategy flagging**
- IV context (free CBOE data or yfinance options chains)
- Strategy candidates: covered calls, protective puts, vertical spreads
- Flagging only — system never executes

**Multi-channel + collaboration**
- Email alerts (Resend, already in v0 as backup; promote to first-class)
- SMS alerts (Twilio, optional)
- Dashboard alert center
- Shareable thesis links (read-only public view)
- Multi-user prep (auth foundations already in place)

**BTC / crypto**
- Separate ingestion pipeline (CoinGecko, CoinMarketCap)
- Crypto-specific factor framework (no fundamentals; on-chain + flow + sentiment)
- Cross-asset correlation
- BTC monitored as a holding

**Commercial readiness**
- Multi-tenant hardening (Supabase RLS policies)
- Onboarding flow for new users
- Pricing model design
- Marketing site + docs site
- Open source decision: full OS, partial (engine OS, data layer proprietary), or closed source SaaS

## Phase 4 — Long horizon

- International equities (LSE, TSE, HKEX) — different data infrastructure
- REITs first, direct real estate later
- Private market signals (PitchBook integration if affordable, IPO/SPAC pipeline tracking)
- Transformer-based recommendation models when transformer-on-tabular catches up to GBMs
- Multi-modal: earnings call audio sentiment, conference video analysis
