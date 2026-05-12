"""Pydantic models mirroring the database schema for typed access."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class Account(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    account_type: str
    rebalance_cadence: str
    next_rebalance_date: date | None = None
    created_at: datetime
    updated_at: datetime


class User(BaseModel):
    id: UUID
    email: str
    display_name: str | None = None
    telegram_chat_id: str | None = None
    created_at: datetime


class UserProfile(BaseModel):
    user_id: UUID
    themes: dict[str, float] = Field(default_factory=dict)
    risk_tolerance: int | None = None
    time_horizon: str | None = None
    max_single_position_pct: Decimal | None = None
    max_sector_pct: Decimal | None = None
    max_industry_pct: Decimal | None = None
    constraints: list[str] = Field(default_factory=list)
    rebalance_preferences: dict[str, Any] = Field(default_factory=dict)
    alert_preferences: dict[str, Any] = Field(default_factory=dict)


class UserTickerOverride(BaseModel):
    user_id: UUID
    ticker: str
    thesis_override: str | None = None
    conviction_override: int | None = None
    position_size_override: Decimal | None = None
    thesis_break_conditions: list[str] = Field(default_factory=list)


class Ticker(BaseModel):
    ticker: str
    name: str | None = None
    cik: str | None = None
    sector: str | None = None
    industry: str | None = None
    market_cap_bucket: str | None = None
    market_cap_value: int | None = None
    in_universe: bool = True
    is_etf: bool = False
    added_to_universe_at: datetime | None = None
    last_refreshed_at: datetime | None = None


class Position(BaseModel):
    id: UUID
    account_id: UUID
    ticker: str
    shares: Decimal
    cost_basis: Decimal | None = None
    acquired_at: date | None = None
    target_weight_pct: Decimal | None = None
    last_rebalance_date: date | None = None
    notes: str | None = None
    updated_at: datetime


class TickerTier(BaseModel):
    user_id: UUID
    account_id: UUID
    ticker: str
    tier: str
    promoted_at: datetime
    promoted_reason: str | None = None
    expires_at: datetime | None = None


class FactorScore(BaseModel):
    id: UUID
    ticker: str
    computed_at: datetime
    model_version: str
    value_score: float | None = None
    quality_score: float | None = None
    growth_score: float | None = None
    momentum_score: float | None = None
    sentiment_score: float | None = None
    technical_score: float | None = None
    composite_score: float | None = None
    composite_zscore: float | None = None
    recommendation: str | None = None
    confidence: float | None = None
    raw_features: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    type: str
    url: str | None = None
    excerpt: str | None = None
    published_at: str | None = None


class Thesis(BaseModel):
    id: UUID | None = None
    user_id: UUID
    account_id: UUID
    ticker: str
    generated_at: datetime | None = None
    model_used: str
    factor_model_version: str | None = None
    trigger_event_id: UUID | None = None
    trigger_reason: str | None = None
    recommendation: str
    confidence: float | None = None
    factor_scores: dict[str, Any] | None = None
    headline: str
    bull_case: str
    bear_case: str
    narrative: str
    thesis_break_conditions: list[str]
    what_changed_since_last: str | None = None
    llm_disagreement: str | None = None
    key_metrics: dict[str, Any] | None = None
    citations: list[Citation]
    status: str = "current"


class Event(BaseModel):
    id: UUID | None = None
    ticker: str
    event_type: str
    occurred_at: datetime
    detected_at: datetime | None = None
    source: str
    source_url: str | None = None
    materiality_score: float | None = None
    raw_data: dict[str, Any] | None = None
    cluster_id: UUID | None = None


class EventCluster(BaseModel):
    id: UUID | None = None
    ticker: str
    cluster_date: date
    primary_event_type: str | None = None
    likely_driver: str | None = None
    event_count: int = 0


class AlertSent(BaseModel):
    id: UUID | None = None
    user_id: UUID
    account_id: UUID | None = None
    ticker: str
    alert_date: date
    cluster_id: UUID | None = None
    severity: str = "medium"
    channel: str = "telegram"
    message: str
    delivered: bool = False
    delivery_response: dict[str, Any] | None = None


class AnomalyScan(BaseModel):
    id: UUID | None = None
    ticker: str
    scan_at: datetime | None = None
    signals: dict[str, Any]
    signal_count: int
    promoted_to_tier_2: bool = False


class JobRun(BaseModel):
    id: UUID | None = None
    job_name: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    status: str = "running"
    records_processed: int | None = None
    errors_count: int = 0
    error_messages: list[str] | None = None
    cost_usd: Decimal | None = None
    metadata: dict[str, Any] | None = None
