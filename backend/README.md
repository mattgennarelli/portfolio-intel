# Backend

Python backend: data ingestion, factor engine, event detection, anomaly scanning, LLM thesis generation, alert delivery, FastAPI dashboard API.

See top-level [README](../README.md), [ARCHITECTURE.md](../ARCHITECTURE.md), and [docs/deployment.md](../docs/deployment.md).

## Module map

```
portfolio_intel/
├── config.py             # Settings via pydantic-settings, .env-driven
├── constants.py          # Sector ETF map, material 8-K item types, etc.
├── db/                   # Supabase Postgres client + repositories
├── data/                 # yfinance, Finnhub, EDGAR, Quiver, FMP, etc.
├── factors/              # V/Q/G/M/S/T factor computations + scoring
├── ml/                   # Phase 2 XGBoost training + inference
├── events/               # Event detection: filings, earnings, analyst, price, drift, etc.
├── anomaly/              # Tier 3 universe scanner + promotion logic
├── narrative/            # Phase 2 social narrative discovery
├── theses/               # Thesis generation: schema, context, prompts, generator
├── llm/                  # Anthropic client wrapper: caching, batch, routing, cost
├── alerts/               # Dedup, cluster, format, deliver (Telegram, email)
├── shadow/               # Pre-launch validation backtest
├── scenarios/            # Phase 2 stress testing
├── jobs/                 # Cron entrypoints (nightly_tier1, universe_scan, etc.)
├── api/                  # FastAPI dashboard backend
├── observability/        # Logfire integration, traces, metrics
└── utils/                # Dates, sectors, math helpers
```

## Quickstart (local dev)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env.example ../.env  # fill in
psql $DATABASE_URL -f src/portfolio_intel/db/migrations/0001_initial_schema.sql
psql $DATABASE_URL -f src/portfolio_intel/db/migrations/0002_factor_weight_versions_seed.sql
python scripts/seed_universe.py
pytest
```

## Running jobs locally

```bash
python -m portfolio_intel.jobs.universe_scan --dry-run
python -m portfolio_intel.jobs.nightly_tier1 --dry-run
python -m portfolio_intel.jobs.weekly_digest --dry-run
```

## Eval harness

```bash
pytest tests/evals -v
```

Eval failures block deploys when prompts under `theses/prompts/` change.

## Shadow validation

```bash
python scripts/run_shadow_validation.py --since 2024-01-01
# Produces a report in stdout + writes to FAILURES.md when failures occur
```
