# API reference

The FastAPI backend exposes a REST API consumed by the Next.js dashboard. Auth via Supabase JWT in `Authorization: Bearer <token>` header.

Base URL: `http://localhost:8000` (dev) / `https://api.portfolio.matthewgennarelli.com` (prod).

## Conventions

- All responses are JSON
- All write endpoints accept JSON
- All endpoints filter by authenticated user (no cross-user data leakage)
- Pagination: `?limit=N&offset=M`, default `limit=50`
- Errors: `{"error": "message", "detail": {...}}` with appropriate HTTP status

## Endpoints

### Holdings

| Method | Path | Description |
|---|---|---|
| GET | `/holdings` | List positions across all accounts |
| GET | `/holdings?account_id=...` | List positions for one account |
| GET | `/holdings/{ticker}` | Position detail with current thesis |
| POST | `/holdings` | Add a position (manual entry) |
| PATCH | `/holdings/{position_id}` | Update shares, cost basis, target weight |
| DELETE | `/holdings/{position_id}` | Close a position |

### Watchlist

| Method | Path | Description |
|---|---|---|
| GET | `/watchlist` | List Tier 2 tickers |
| POST | `/watchlist` | Add a ticker to Tier 2 manually |
| DELETE | `/watchlist/{ticker}` | Demote to Tier 3 (dismiss) |
| POST | `/watchlist/{ticker}/promote` | Promote to Tier 1 (creates a position with shares=0 placeholder) |

### Universe

| Method | Path | Description |
|---|---|---|
| GET | `/universe?sector=...&search=...` | List Tier 3 tickers (filterable, paginated) |
| GET | `/universe/{ticker}` | Ticker detail (no thesis, no factor scores until promoted) |
| GET | `/universe/{ticker}/anomalies` | Recent anomaly scans |

### Theses

| Method | Path | Description |
|---|---|---|
| GET | `/theses/{ticker}` | Current thesis for ticker (across all accounts user owns it in) |
| GET | `/theses/{ticker}/history` | All theses for ticker, newest first |
| POST | `/theses/{ticker}/regenerate` | Force regeneration (Opus 4.7) |
| GET | `/theses/{ticker}/diff/{other_thesis_id}` | Diff two theses |

### Events

| Method | Path | Description |
|---|---|---|
| GET | `/events?ticker=...&since=...` | Recent events, optionally filtered |
| GET | `/events/{event_id}` | Event detail |
| GET | `/events/clusters/{cluster_id}` | All events in a cluster + likely driver |

### Alerts

| Method | Path | Description |
|---|---|---|
| GET | `/alerts?since=...` | Recent alerts sent |
| GET | `/alerts/{alert_id}` | Alert detail |
| POST | `/alerts/test` | Send a test alert via Telegram (admin) |

### Profile

| Method | Path | Description |
|---|---|---|
| GET | `/profile` | Current profile state |
| PATCH | `/profile` | Update profile fields |
| GET | `/profile/history` | Profile snapshots over time |
| GET | `/profile/overrides/{ticker}` | Per-ticker overrides |
| PATCH | `/profile/overrides/{ticker}` | Update per-ticker overrides |

### Chat

| Method | Path | Description |
|---|---|---|
| POST | `/chat` | Streaming chat (SSE) — see frontend `/api/chat/route.ts` for direct frontend handling |
| GET | `/chat/sessions` | List chat sessions |
| GET | `/chat/sessions/{session_id}/messages` | Messages in session |

### Scenarios (Phase 2)

| Method | Path | Description |
|---|---|---|
| GET | `/scenarios/correlation` | Cross-holding correlation matrix |
| POST | `/scenarios/stress-test` | Run a named scenario |
| GET | `/scenarios/factor-exposure` | Factor exposure across portfolio |

### Webhooks

| Method | Path | Description |
|---|---|---|
| POST | `/webhooks/telegram` | Telegram inbound (commands like `/regenerate PLTR`) — Phase 1.5 |

## Schema references

Response schemas are defined in `backend/src/portfolio_intel/api/routes/*.py` using Pydantic models. The frontend mirrors these in `packages/shared-types/src/index.ts`.
