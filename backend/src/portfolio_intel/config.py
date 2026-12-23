"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH) if ENV_PATH.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Anthropic
    anthropic_api_key: str = ""
    anthropic_model_haiku: str = "claude-haiku-4-5-20251001"
    anthropic_model_sonnet: str = "claude-sonnet-4-6"
    anthropic_model_opus: str = "claude-opus-4-7"

    # Supabase / Postgres
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    database_url: str = "postgresql://postgres:postgres@localhost:54322/postgres"

    # Data providers
    finnhub_api_key: str = ""
    edgar_user_agent: str = "Matt Gennarelli you@example.com"
    quiver_api_key: str = ""
    fmp_api_key: str = ""
    twitter_api_io_key: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "portfolio-intel:v0.1"

    # Alerts
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    resend_api_key: str = ""
    alert_from_email: str = "alerts@portfolio.matthewgennarelli.com"

    # Observability
    logfire_token: str = ""
    log_level: str = "INFO"

    # Runtime
    # Anything but an explicit "development" is treated as production (no dev token).
    environment: str = "production"
    app_user_id: str = ""
    daily_llm_cost_alert_usd: float = 5.00
    daily_llm_cost_hard_limit_usd: float = 20.00


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
