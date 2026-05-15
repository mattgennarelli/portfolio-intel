-- Account-level transactions log. Every cash flow (deposit, withdraw, buy, sell)
-- is a row here. positions and account.realized_gain are projections; cash
-- balance and total deposits are derived as SUM(amount) filtered by type.
--
-- amount is signed in account units: deposit/sell are positive (cash in),
-- withdraw/buy are negative (cash out). Cash = SUM(amount).

CREATE TABLE IF NOT EXISTS transactions (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  type          TEXT NOT NULL CHECK (type IN ('deposit','withdraw','buy','sell')),
  ticker        TEXT REFERENCES tickers(ticker),
  shares        DECIMAL,
  price         DECIMAL,
  amount        DECIMAL NOT NULL,
  realized_gain DECIMAL,
  occurred_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  notes         TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_transactions_account_time
  ON transactions(account_id, occurred_at DESC);
