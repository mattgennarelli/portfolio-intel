"""Shared setup for the demo seed and export scripts.

Import this before anything from ``portfolio_intel``: it pins the settings the
demo depends on and blanks every credential, so values in a local ``.env``
(environment variables take precedence over it) can never reach a demo build.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID

from dotenv import dotenv_values

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
DEMO_USER_ID = UUID("00000000-0000-4000-8000-000000000001")
DEMO_ACCOUNT_ID = UUID("00000000-0000-4000-8000-000000000002")

_BLANKED = (
    "SUPABASE_URL",
    "SUPABASE_ANON_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "FINNHUB_API_KEY",
    "QUIVER_API_KEY",
    "FMP_API_KEY",
    "TWITTER_API_IO_KEY",
    "REDDIT_CLIENT_ID",
    "REDDIT_CLIENT_SECRET",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "RESEND_API_KEY",
    "LOGFIRE_TOKEN",
)


def configure(*, keep_from_env_file: tuple[str, ...] = ()) -> None:
    """Point the app at the throwaway database and drop every secret not asked for."""
    url = os.environ.get("DEMO_DATABASE_URL", "")
    if urlparse(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        sys.exit("Set DEMO_DATABASE_URL to a throwaway Postgres on localhost. It gets wiped.")
    os.environ["DATABASE_URL"] = url
    os.environ["ENVIRONMENT"] = "development"
    os.environ["APP_USER_ID"] = str(DEMO_USER_ID)
    for name in set(_BLANKED) - set(keep_from_env_file):
        os.environ[name] = ""
    # SEC wants a contact address and refuses some requests without one. It is
    # only sent when a script asks for it, and never falls back to the app default.
    agent = os.environ.get("DEMO_EDGAR_USER_AGENT")
    if not agent and "EDGAR_USER_AGENT" in keep_from_env_file:
        agent = os.environ.get("EDGAR_USER_AGENT") or dotenv_values(_ENV_FILE).get("EDGAR_USER_AGENT")
    os.environ["EDGAR_USER_AGENT"] = agent or "portfolio-intel-demo"
    if "ANTHROPIC_API_KEY" not in keep_from_env_file:
        os.environ.setdefault("ANTHROPIC_API_KEY", "")
