# API reference

The FastAPI backend exposes a REST API consumed by the Next.js dashboard. Auth via Supabase JWT in `Authorization: Bearer <token>` header.

Base URL: `http://localhost:8000` in development.

## Conventions

- All responses are JSON
- All write endpoints accept JSON
- Every route requires the owner's token
- Pagination: `?limit=N&offset=M`, default `limit=50`
- Errors: `{"detail": "..."}` with an HTTP status code

## Endpoints

Generated from `api/routes/`.

| Method | Path |
|---|---|
| GET | `/advisor/picks` |
| GET | `/advisor/picks/facets` |
| GET | `/advisor/view` |
| GET | `/advisor/thesis/{ticker}` |
| POST | `/advisor/thesis/{ticker}/generate` |
| POST | `/advisor/actions/{action_id}/state` |
| GET | `/advisor/actions` |
| GET | `/alerts` |
| POST | `/alerts/test` |
| POST | `/chat` |
| GET | `/events` |
| GET | `/events/{event_id}` |
| GET | `/events/clusters/{cluster_id}` |
| GET | `/holdings` |
| GET | `/holdings/{ticker}` |
| POST | `/holdings` |
| POST | `/holdings/sell` |
| DELETE | `/holdings/{position_id}` |
| GET | `/holdings/{ticker}/drift` |
| GET | `/portfolio/snapshot` |
| GET | `/portfolio/live-prices` |
| GET | `/profile` |
| PATCH | `/profile` |
| GET | `/profile/overrides/{ticker}` |
| PATCH | `/profile/overrides/{ticker}` |
| GET | `/scenarios/correlation` |
| GET | `/scenarios/factor-exposure` |
| POST | `/scenarios/stress-test` |
| GET | `/theses/{ticker}` |
| GET | `/theses/{ticker}/history` |
| POST | `/theses/{ticker}/regenerate` |
| GET | `/transactions` |
| POST | `/transactions` |
| GET | `/universe` |
| GET | `/universe/{ticker}` |
| GET | `/universe/{ticker}/anomalies` |
| GET | `/universe/{ticker}/detail` |
| GET | `/watchlist` |
| POST | `/watchlist` |
| DELETE | `/watchlist/{ticker}` |

## Schema references

Request bodies are Pydantic models in `backend/src/portfolio_intel/api/routes/`. Shared frontend types are in `packages/shared-types/src/index.ts`.
