"""FastAPI app entry — mounts route modules and CORS."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import (
    advisor,
    alerts,
    chat,
    events,
    holdings,
    portfolio,
    profile,
    scenarios,
    theses,
    transactions,
    universe,
    watchlist,
)

app = FastAPI(title="Portfolio Intel API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://portfolio.matthewgennarelli.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(holdings.router, prefix="/holdings", tags=["holdings"])
app.include_router(portfolio.router, prefix="/portfolio", tags=["portfolio"])
app.include_router(watchlist.router, prefix="/watchlist", tags=["watchlist"])
app.include_router(universe.router, prefix="/universe", tags=["universe"])
app.include_router(theses.router, prefix="/theses", tags=["theses"])
app.include_router(events.router, prefix="/events", tags=["events"])
app.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
app.include_router(profile.router, prefix="/profile", tags=["profile"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
app.include_router(scenarios.router, prefix="/scenarios", tags=["scenarios"])
app.include_router(transactions.router, prefix="/transactions", tags=["transactions"])
app.include_router(advisor.router, prefix="/advisor", tags=["advisor"])
