-- ============================================================================
-- 0001_initial_schema.sql
-- Initial Postgres schema for portfolio-intel.
-- See ARCHITECTURE.md and ADRs/006-multi-account-from-day-one.md for design notes.
-- ============================================================================

-- Extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
-- pgvector enabled in Phase 2 migration; left out of v0 to keep extension surface minimal

-- ============================================================================
-- Enums
-- ============================================================================
CREATE TYPE account_type AS ENUM (
  'roth_ira',
  'traditional_ira',
  'taxable_brokerage',
  'crypto',
  'other'
);

CREATE TYPE rebalance_cadence AS ENUM (
  'annual',
  'semi_annual',
  'quarterly',
  'trigger_based',
  'continuous'
);

CREATE TYPE tier_level AS ENUM (
  'holding',
  'watchlist',
  'universe',
  'dismissed'
);

CREATE TYPE thesis_status AS ENUM (
  'current',
  'stale',
  'superseded',
  'rejected'
);

CREATE TYPE event_type AS ENUM (
  'filing_8k',
  'filing_10k',
  'filing_10q',
  'filing_form4',
  'filing_proxy',
  'earnings_release',
  'earnings_beat',
  'earnings_miss',
  'guidance_change',
  'guidance_raised',
  'guidance_lowered',
  'analyst_upgrade',
  'analyst_downgrade',
  'pt_change_up',
  'pt_change_down',
  'coverage_initiation',
  'price_anomaly_up',
  'price_anomaly_down',
  'volume_anomaly',
  'news_spike',
  'sentiment_shift_positive',
  'sentiment_shift_negative',
  'insider_sale_significant',
  'insider_buy_significant',
  'congressional_trade_buy',
  'congressional_trade_sell',
  'options_unusual_volume',
  'social_mention_spike',
  'drift_alert',
  'rebalance_window_open',
  'recommendation_change',
  'thesis_break_triggered',
  'sector_rotation',
  'macro_event'
);

CREATE TYPE alert_severity AS ENUM (
  'info',
  'low',
  'medium',
  'high',
  'critical'
);

CREATE TYPE alert_channel AS ENUM (
  'telegram',
  'email',
  'dashboard_only',
  'sms'
);

CREATE TYPE job_status AS ENUM (
  'running',
  'success',
  'failed',
  'partial'
);

-- ============================================================================
-- Users + accounts
-- ============================================================================
CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           TEXT UNIQUE NOT NULL,
  display_name    TEXT,
  telegram_chat_id TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE accounts (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name                TEXT NOT NULL,
  account_type        account_type NOT NULL,
  rebalance_cadence   rebalance_cadence NOT NULL DEFAULT 'annual',
  next_rebalance_date DATE,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_accounts_user ON accounts(user_id);

-- ============================================================================
-- User profiles (sparse overlay, conversational)
-- ============================================================================
CREATE TABLE user_profiles (
  id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                  UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  themes                   JSONB NOT NULL DEFAULT '{}'::jsonb,
  risk_tolerance           INTEGER CHECK (risk_tolerance BETWEEN 1 AND 10),
  time_horizon             TEXT,
  max_single_position_pct  DECIMAL,
  max_sector_pct           DECIMAL,
  max_industry_pct         DECIMAL,
  constraints              JSONB NOT NULL DEFAULT '[]'::jsonb,
  rebalance_preferences    JSONB NOT NULL DEFAULT '{}'::jsonb,
  alert_preferences        JSONB NOT NULL DEFAULT '{}'::jsonb,
  updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE user_profile_history (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  snapshot    JSONB NOT NULL,
  reason      TEXT,
  snapshot_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_profile_history_user ON user_profile_history(user_id, snapshot_at DESC);

CREATE TABLE user_ticker_overrides (
  id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                  UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  ticker                   TEXT NOT NULL,
  thesis_override          TEXT,
  conviction_override      INTEGER CHECK (conviction_override BETWEEN 1 AND 10),
  position_size_override   DECIMAL,
  thesis_break_conditions  JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, ticker)
);

-- ============================================================================
-- Tickers (universe)
-- ============================================================================
CREATE TABLE tickers (
  ticker                TEXT PRIMARY KEY,
  name                  TEXT,
  cik                   TEXT,
  sector                TEXT,
  industry              TEXT,
  market_cap_bucket     TEXT,
  market_cap_value      BIGINT,
  in_universe           BOOLEAN NOT NULL DEFAULT TRUE,
  is_etf                BOOLEAN NOT NULL DEFAULT FALSE,
  added_to_universe_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_refreshed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_tickers_sector ON tickers(sector) WHERE in_universe = TRUE;
CREATE INDEX idx_tickers_cik ON tickers(cik);

-- ============================================================================
-- Three-tier classification (per user × account × ticker)
-- ============================================================================
CREATE TABLE ticker_tiers (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  account_id      UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  ticker          TEXT NOT NULL REFERENCES tickers(ticker),
  tier            tier_level NOT NULL,
  promoted_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  promoted_reason TEXT,
  expires_at      TIMESTAMPTZ,
  UNIQUE (user_id, account_id, ticker)
);
CREATE INDEX idx_ticker_tiers_lookup ON ticker_tiers(user_id, tier);
CREATE INDEX idx_ticker_tiers_expiring ON ticker_tiers(expires_at) WHERE tier = 'watchlist' AND expires_at IS NOT NULL;

-- ============================================================================
-- Positions (per account)
-- ============================================================================
CREATE TABLE positions (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id          UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  ticker              TEXT NOT NULL REFERENCES tickers(ticker),
  shares              DECIMAL NOT NULL,
  cost_basis          DECIMAL,
  acquired_at         DATE,
  target_weight_pct   DECIMAL,
  last_rebalance_date DATE,
  notes               TEXT,
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (account_id, ticker)
);
CREATE INDEX idx_positions_account ON positions(account_id);

-- ============================================================================
-- Prices (daily, EOD)
-- ============================================================================
CREATE TABLE prices_daily (
  ticker     TEXT NOT NULL REFERENCES tickers(ticker),
  date       DATE NOT NULL,
  open       DECIMAL,
  high       DECIMAL,
  low        DECIMAL,
  close      DECIMAL,
  adj_close  DECIMAL,
  volume     BIGINT,
  PRIMARY KEY (ticker, date)
);
CREATE INDEX idx_prices_recent ON prices_daily(ticker, date DESC);

-- ============================================================================
-- Fundamentals (latest reported)
-- ============================================================================
CREATE TABLE fundamentals (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker        TEXT NOT NULL REFERENCES tickers(ticker),
  fiscal_period TEXT,
  fiscal_year   INTEGER,
  reported_at   TIMESTAMPTZ,
  data          JSONB NOT NULL,
  source        TEXT,
  UNIQUE (ticker, fiscal_period, fiscal_year)
);
CREATE INDEX idx_fundamentals_ticker ON fundamentals(ticker, reported_at DESC);

-- ============================================================================
-- Factor weight versions + factor scores
-- ============================================================================
CREATE TABLE factor_weight_versions (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  version_name        TEXT UNIQUE NOT NULL,
  description         TEXT,
  weights             JSONB NOT NULL,
  is_active           BOOLEAN NOT NULL DEFAULT FALSE,
  model_artifact_url  TEXT,
  trained_on          TEXT,
  validation_metrics  JSONB,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_active_factor_version
  ON factor_weight_versions(is_active) WHERE is_active = TRUE;

CREATE TABLE factor_scores (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker            TEXT NOT NULL REFERENCES tickers(ticker),
  computed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  model_version     TEXT NOT NULL REFERENCES factor_weight_versions(version_name),
  value_score       DECIMAL,
  quality_score     DECIMAL,
  growth_score      DECIMAL,
  momentum_score    DECIMAL,
  sentiment_score   DECIMAL,
  technical_score   DECIMAL,
  composite_score   DECIMAL,
  composite_zscore  DECIMAL,
  recommendation    TEXT,
  confidence        DECIMAL CHECK (confidence BETWEEN 0 AND 1),
  raw_features      JSONB
);
CREATE INDEX idx_factor_scores_latest ON factor_scores(ticker, computed_at DESC);
CREATE INDEX idx_factor_scores_recommendation
  ON factor_scores(recommendation, computed_at DESC);

-- ============================================================================
-- Theses (per user × account × ticker, versioned)
-- ============================================================================
CREATE TABLE theses (
  id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                  UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  account_id               UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  ticker                   TEXT NOT NULL REFERENCES tickers(ticker),
  generated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  model_used               TEXT NOT NULL,
  factor_model_version     TEXT,
  trigger_event_id         UUID,
  trigger_reason           TEXT,
  recommendation           TEXT NOT NULL,
  confidence               DECIMAL,
  factor_scores            JSONB,
  headline                 TEXT NOT NULL,
  bull_case                TEXT NOT NULL,
  bear_case                TEXT NOT NULL,
  narrative                TEXT NOT NULL,
  thesis_break_conditions  JSONB NOT NULL,
  what_changed_since_last  TEXT,
  llm_disagreement         TEXT,
  key_metrics              JSONB,
  citations                JSONB NOT NULL,
  status                   thesis_status NOT NULL DEFAULT 'current',
  superseded_by            UUID REFERENCES theses(id)
);
CREATE INDEX idx_theses_current ON theses(user_id, ticker, status) WHERE status = 'current';
CREATE INDEX idx_theses_account ON theses(account_id, generated_at DESC);

-- ============================================================================
-- Events
-- ============================================================================
CREATE TABLE event_clusters (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker              TEXT NOT NULL REFERENCES tickers(ticker),
  cluster_date        DATE NOT NULL,
  primary_event_type  event_type,
  likely_driver       TEXT,
  event_count         INTEGER NOT NULL DEFAULT 0,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_clusters_ticker_date ON event_clusters(ticker, cluster_date DESC);

CREATE TABLE events (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker             TEXT NOT NULL REFERENCES tickers(ticker),
  event_type         event_type NOT NULL,
  occurred_at        TIMESTAMPTZ NOT NULL,
  detected_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  source             TEXT NOT NULL,
  source_url         TEXT,
  materiality_score  DECIMAL CHECK (materiality_score BETWEEN 0 AND 1),
  raw_data           JSONB,
  cluster_id         UUID REFERENCES event_clusters(id) ON DELETE SET NULL
);
CREATE INDEX idx_events_ticker_recent ON events(ticker, occurred_at DESC);
CREATE INDEX idx_events_cluster ON events(cluster_id);
CREATE INDEX idx_events_type_recent ON events(event_type, occurred_at DESC);

-- ============================================================================
-- Alerts
-- ============================================================================
CREATE TABLE alerts_sent (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id               UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  account_id            UUID REFERENCES accounts(id) ON DELETE SET NULL,
  ticker                TEXT NOT NULL REFERENCES tickers(ticker),
  alert_date            DATE NOT NULL,
  cluster_id            UUID REFERENCES event_clusters(id) ON DELETE SET NULL,
  severity              alert_severity NOT NULL DEFAULT 'medium',
  channel               alert_channel NOT NULL DEFAULT 'telegram',
  message               TEXT NOT NULL,
  delivered             BOOLEAN NOT NULL DEFAULT FALSE,
  delivery_attempted_at TIMESTAMPTZ,
  delivery_response     JSONB,
  sent_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, ticker, alert_date)
);
CREATE INDEX idx_alerts_recent ON alerts_sent(user_id, alert_date DESC);

-- ============================================================================
-- Anomaly scans + baselines
-- ============================================================================
CREATE TABLE anomaly_scans (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker                TEXT NOT NULL REFERENCES tickers(ticker),
  scan_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  signals               JSONB NOT NULL,
  signal_count          INTEGER NOT NULL,
  promoted_to_tier_2    BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX idx_anomalies_recent ON anomaly_scans(ticker, scan_at DESC);
CREATE INDEX idx_anomalies_promoted ON anomaly_scans(scan_at DESC) WHERE promoted_to_tier_2 = TRUE;

CREATE TABLE tier3_baselines (
  ticker      TEXT NOT NULL REFERENCES tickers(ticker),
  metric      TEXT NOT NULL,
  window_days INTEGER NOT NULL,
  mean        DECIMAL,
  stdev       DECIMAL,
  computed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (ticker, metric, window_days)
);

-- ============================================================================
-- News articles cache
-- ============================================================================
CREATE TABLE news_articles (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker          TEXT NOT NULL REFERENCES tickers(ticker),
  published_at    TIMESTAMPTZ NOT NULL,
  source          TEXT,
  headline        TEXT,
  url             TEXT UNIQUE,
  summary         TEXT,
  sentiment_score DECIMAL,
  raw_data        JSONB,
  fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_news_ticker_recent ON news_articles(ticker, published_at DESC);

-- ============================================================================
-- LLM cost tracking
-- ============================================================================
CREATE TABLE llm_costs (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  occurred_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  purpose              TEXT NOT NULL,
  ticker               TEXT,
  model                TEXT NOT NULL,
  input_tokens         INTEGER,
  output_tokens        INTEGER,
  cached_input_tokens  INTEGER,
  cost_usd             DECIMAL,
  batch_api            BOOLEAN NOT NULL DEFAULT FALSE,
  latency_ms           INTEGER,
  metadata             JSONB
);
CREATE INDEX idx_llm_costs_recent ON llm_costs(occurred_at DESC);
CREATE INDEX idx_llm_costs_purpose ON llm_costs(purpose, occurred_at DESC);

-- ============================================================================
-- Job runs (cron health)
-- ============================================================================
CREATE TABLE job_runs (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_name           TEXT NOT NULL,
  started_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at       TIMESTAMPTZ,
  status             job_status NOT NULL DEFAULT 'running',
  records_processed  INTEGER,
  errors_count       INTEGER NOT NULL DEFAULT 0,
  error_messages     JSONB,
  cost_usd           DECIMAL,
  metadata           JSONB
);
CREATE INDEX idx_jobs_recent ON job_runs(job_name, started_at DESC);

-- ============================================================================
-- Shadow mode validation
-- ============================================================================
CREATE TABLE shadow_mode_runs (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker                TEXT NOT NULL REFERENCES tickers(ticker),
  recommendation_date   DATE NOT NULL,
  factor_model_version  TEXT NOT NULL,
  recommendation        TEXT,
  composite_score       DECIMAL,
  actual_return_30d     DECIMAL,
  actual_return_60d     DECIMAL,
  actual_return_90d     DECIMAL,
  actual_return_180d    DECIMAL,
  sector_return_30d     DECIMAL,
  sector_return_60d     DECIMAL,
  sector_return_90d     DECIMAL,
  sector_return_180d    DECIMAL,
  computed_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_shadow_lookup
  ON shadow_mode_runs(factor_model_version, recommendation, recommendation_date);

-- ============================================================================
-- Conversational chat history
-- ============================================================================
CREATE TABLE chat_sessions (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  ended_at      TIMESTAMPTZ,
  message_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE chat_messages (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id  UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool', 'system')),
  content     TEXT NOT NULL,
  tool_calls  JSONB,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_chat_messages_session ON chat_messages(session_id, created_at);

-- ============================================================================
-- Eval runs
-- ============================================================================
CREATE TABLE eval_runs (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ran_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  prompt_version  TEXT,
  model           TEXT,
  total_cases     INTEGER,
  passed          INTEGER,
  failed          INTEGER,
  results         JSONB
);
CREATE INDEX idx_eval_runs_recent ON eval_runs(ran_at DESC);
