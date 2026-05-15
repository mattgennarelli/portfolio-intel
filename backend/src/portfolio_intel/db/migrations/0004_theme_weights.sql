-- ADR 011 rev 5: proportional theme weights per ticker.
-- JSONB shape: {"<theme>": <share>, ...}  with shares summing to ~1.0.
-- Themes are lazily LLM-classified at tier-2 promotion; user can override
-- via user_ticker_overrides.theme_weights when present.

ALTER TABLE tickers ADD COLUMN IF NOT EXISTS theme_weights JSONB;
ALTER TABLE tickers ADD COLUMN IF NOT EXISTS theme_classifier_version TEXT;
ALTER TABLE tickers ADD COLUMN IF NOT EXISTS theme_classified_at TIMESTAMPTZ;

ALTER TABLE user_ticker_overrides ADD COLUMN IF NOT EXISTS theme_weights JSONB;

-- ETF cap (ADR 011 rev 5): broad/sector ETFs have their own ceiling distinct
-- from the per-name cap. Defaults applied in code, not as column default, so
-- existing rows surface explicit nulls for tuning.
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS max_etf_position_pct DECIMAL;
