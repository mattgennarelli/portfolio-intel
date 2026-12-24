# Portfolio Intel

A single-user portfolio advisor. A factor model rates stocks, a rules engine suggests trades against a target mix, and Claude writes a thesis explaining a holding's rating. The model does not decide the rating.

**Demo:** _link coming_ (read-only, fictional portfolio, real market data saved on 2026-12-23)

![Demo: suggested actions for the fictional portfolio](docs/demo.png)

## Architecture

```
Yahoo Finance, Finnhub, SEC EDGAR
              │
              ▼
   Postgres (Supabase) ──► factor engine ──► rating per ticker
              │                                   │
              │                                   ├─► advisor: regime → target mix → actions
              │                                   └─► Claude: thesis JSON, validated by Pydantic
              ▼
   FastAPI ──► Next.js dashboard

   demo: database ──► scripts/demo_export.py ──► JSON files ──► Next.js (no backend)
```

Python 3.11 and FastAPI in `backend/`, Next.js in `frontend/`.

## Three decisions

**1. The factor model decides, the LLM explains.** Six factor groups (value 0.20, quality 0.20, growth 0.15, momentum 0.20, sentiment 0.15, technical 0.10) are z-scored within sector (sectors with fewer than 20 stocks are pooled together) and combined into one score, which maps to a rating. Funds are scored on their own features. Claude receives the rating as input and may only say it disagrees, naming the rating it would pick. ([ADR 010](ADRs/010-llm-as-synthesis-not-decision.md), `factors/`)

**2. One shared score, a rating per holder.** The stored score knows nothing about anyone's positions. When a holding is read, its rating is recomputed with the holder's drift from target, so two users can see HOLD and TRIM for the same score. (`portfolio/snapshot.py`)

**3. Evals replay recorded responses.** CI needs no API key. The responses are tied to a hash of the prompts and schema, so changing either fails CI until they are recorded again. A case that is allowed to fail is listed with its reason, and CI also fails if it starts passing. (`backend/tests/evals/`)

## Built

- Factor scoring for stocks and ETFs, and rating buckets
- Advisor: market regime, target mix, difference from holdings, suggested actions
- Theses that cite the supplied headlines and filing links, with prompt caching, a retry on invalid output and a daily spend limit
- Eval harness: 6 cases, 5 passing, 1 known failure
- Owner-only API: every route that spends or writes checks one user ID on the server
- Read-only demo mode

Code exists for event detection, an anomaly scanner, Telegram and email alerts, scheduled jobs and a chat panel. None of it is shown in the demo, and it has not been run as a live service.

## Planned, not built

- Checking the factor weights against forward returns. A harness exists but has not been run, so **the weights are untested judgment calls**.
- Trained (XGBoost) weights in place of hand-set ones
- Retrieval over filing text
- Multiple users

[ROADMAP.md](ROADMAP.md), [ARCHITECTURE.md](ARCHITECTURE.md) and `docs/` are design notes and include planned work.

## Run it

The demo needs no database or API keys:

```bash
npm install
cd frontend
NEXT_PUBLIC_DEMO_MODE=true npm run build
npm start
```

Tests and evals (no keys, no network calls to a model):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m tests.evals.runner
```

To rebuild the demo data you need a throwaway Postgres with pgvector on localhost (it gets wiped), an Anthropic API key, and a contact address in `EDGAR_USER_AGENT` as the SEC requires. `demo_theses.py` makes paid calls.

```bash
cd backend
export DEMO_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/demo
python scripts/demo_seed.py
python scripts/demo_theses.py
python scripts/demo_export.py
```

The full app also needs a Supabase project: see [docs/deployment.md](docs/deployment.md).

## Limitations

- **Not investment advice.** The weights have never been validated.
- **The model does not read filings.** It gets factor scores, news headlines and filing metadata (form type, date, link).
- **One eval case fails.** `binary_catalyst_disagreement` returns a thesis-break condition with no number or date, against the prompt's rule. It is recorded in [known_failures.yaml](backend/tests/evals/known_failures.yaml).
- **Theses can state things that were not in their input,** such as historical valuation ranges from the model's training data. The evals check citation links and portfolio weights, not every figure.
- **Stock rating and portfolio action answer different questions.** The rating comes from a ticker's score and, for holdings, drift; the action comes from the target mix. In the demo COST, JNJ, NVDA and XOM are rated HOLD with a TRIM action, and CROX, HAE, VYM and XLU are rated HOLD with a BUY. Tickers rated AVOID, SELL or STRONG_SELL are never suggested as buys, so a target slot can be left without a pick.
- **Some holdings have no thesis** in the demo. Funds had no company filings to cite, and the COST thesis was removed because it got a subtraction wrong.
- **The sentiment factor is empty** in the demo data.
- **Sector scoring barely applies in the demo.** Only Information Technology has 20 or more stocks among the 97 tickers, so the other stocks are scored against one pooled group.
- **A thesis keeps the rating it was written with,** even if the live rating later changes. If a ticker is held in two accounts, the ticker page uses the first account.

## License

MIT, see [LICENSE](LICENSE).
