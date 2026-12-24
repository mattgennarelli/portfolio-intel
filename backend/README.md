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
├── ml/                   # XGBoost training + inference (planned, not used)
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
for f in src/portfolio_intel/db/migrations/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$f"; done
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
python -m tests.evals.runner
```

CI runs the recorded eval cases; see `tests/evals/known_failures.yaml` for the one that fails.

## Shadow validation

```bash
python scripts/run_shadow_validation.py --since 2024-01-01
# Produces a report in stdout + writes to FAILURES.md when failures occur
```
