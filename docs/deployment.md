# Deployment

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How to set up the system from scratch — local dev, Supabase, secrets, Telegram, GitHub Actions cron, Vercel for the dashboard.

## Prerequisites

- Python 3.11+
- Node 20+
- A Supabase project (free tier OK for v0)
- Anthropic API key
- Finnhub API key (free tier)
- A Telegram bot (instructions below)
- (Optional) Quiver Quant API key for Phase 1.5
- (Phase 2) FMP Starter, TwitterAPI.io, Reddit API credentials

## Local development

```bash
# Clone
git clone https://github.com/<you>/portfolio-intel
cd portfolio-intel

# Backend setup
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Environment
cp ../.env.example ../.env
# fill in values

# Supabase local (optional — alternatively use a hosted Supabase project)
brew install supabase/tap/supabase
supabase start
# This starts local Postgres on port 54322

# Apply migrations
psql $DATABASE_URL -f src/portfolio_intel/db/migrations/0001_initial_schema.sql
psql $DATABASE_URL -f src/portfolio_intel/db/migrations/0002_factor_weight_versions_seed.sql

# Seed universe
python scripts/seed_universe.py

# Backfill prices (2 years for universe — takes a while)
python scripts/backfill_prices.py --since 2024-01-01

# Run tests
pytest

# Run a thesis end-to-end (requires Anthropic key)
python -m portfolio_intel.jobs.nightly_tier1 --dry-run

# Frontend
cd ../frontend
npm install
cp .env.example .env.local
# fill in
npm run dev
# open http://localhost:3000
```

## Supabase setup

1. Create a project at [supabase.com](https://supabase.com)
2. Note `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` from Settings → API
3. `DATABASE_URL` from Settings → Database → Connection string (URI format, use the pooler URL for serverless workloads)
4. Apply migrations via Supabase SQL editor or `psql` against the connection string
5. Enable pgvector when Phase 2 starts: SQL editor → `CREATE EXTENSION IF NOT EXISTS vector;`

## Telegram bot

1. Open Telegram, search for `@BotFather`
2. Send `/newbot`, follow prompts. Save the bot token → `TELEGRAM_BOT_TOKEN`
3. Send a message to your new bot from your personal Telegram account
4. In a browser: `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
5. Find your chat ID in the response (look for `"chat":{"id":123456}`) → `TELEGRAM_CHAT_ID`
6. Test: `python -m portfolio_intel.alerts.telegram --test "hello from portfolio-intel"`

## GitHub Actions cron

Workflows live in `.github/workflows/`. They use `${{ secrets.* }}` — set these in your repo settings:
- `ANTHROPIC_API_KEY`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- `DATABASE_URL`
- `FINNHUB_API_KEY`
- `EDGAR_USER_AGENT`
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- `LOGFIRE_TOKEN`
- `APP_USER_ID`

Workflows:
- `nightly-tier1-monitor.yml` — 0 5 * * * UTC (1am ET): Tier 1 thesis refresh + alert delivery
- `universe-scan-4hourly.yml` — 0 13,17,21,1 * * * UTC: Tier 3 anomaly scan
- `weekly-universe-refresh.yml` — 0 6 * * 0 UTC: refresh universe membership
- `weekly-digest.yml` — 0 14 * * 6 UTC (10am ET Sat): user-facing digest

## Vercel (frontend)

1. Connect repo to Vercel
2. Set root directory to `frontend/`
3. Environment variables:
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `ANTHROPIC_API_KEY` (server-side, for `/api/chat`)
   - `NEXT_PUBLIC_API_BASE_URL` (your FastAPI deployment URL)
4. Deploy. Add a custom domain if you want one.

## Backend hosting (FastAPI)

The dashboard's FastAPI backend can run on:
- **Railway** ($5/mo hobby) — simplest
- **Fly.io** (free tier covers v0)
- **Render** (free tier with cold starts; not recommended for production but fine for v0)

The cron jobs (GitHub Actions) do most of the heavy lifting and don't depend on the FastAPI backend. The backend is only needed for the dashboard.

## Production checklist

- [ ] All `.env` values filled in `.env` locally; mirrored in GitHub Actions secrets and Vercel
- [ ] Supabase migrations applied
- [ ] Universe seeded (`scripts/seed_universe.py`)
- [ ] Prices backfilled (`scripts/backfill_prices.py`)
- [ ] Shadow mode validation passed (`scripts/run_shadow_validation.py`) (not yet run)
- [ ] Telegram bot configured and test alert delivered
- [ ] Cron workflows enabled
- [ ] Hard cost limit configured (`DAILY_LLM_COST_HARD_LIMIT_USD`)
- [ ] User signed in to dashboard, default account created
- [ ] First thesis generated and reviewed in dashboard
