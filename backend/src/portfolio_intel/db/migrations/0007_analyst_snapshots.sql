-- Daily snapshot of analyst-derived fields from yfinance Ticker.info.
-- Lets us derive 90-day deltas (PT change, forward EPS revision) locally
-- without paying for Finnhub price_target/eps_estimates endpoints.
-- One row per (ticker, snapshot_date); idempotent on rerun via PK upsert.

CREATE TABLE IF NOT EXISTS analyst_snapshots (
  ticker                 TEXT NOT NULL REFERENCES tickers(ticker),
  snapshot_date          DATE NOT NULL,
  target_mean_price      DECIMAL,
  target_high_price      DECIMAL,
  target_low_price       DECIMAL,
  target_median_price    DECIMAL,
  recommendation_mean    DECIMAL,
  num_analyst_opinions   INTEGER,
  forward_eps            DECIMAL,
  trailing_eps           DECIMAL,
  forward_pe             DECIMAL,
  fetched_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (ticker, snapshot_date)
);

CREATE INDEX IF NOT EXISTS idx_analyst_snapshots_ticker_date
  ON analyst_snapshots(ticker, snapshot_date DESC);
