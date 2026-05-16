-- 0008_action_state.sql — action persistence for PM advisor.
--
-- Tracks each proposed action across runs so the UI can show:
--   - "Suggested 14 days ago, still recommended" — recurring proposals
--   - dismissed / snoozed state survives across recompute cycles
--   - one row per (user_id, dedupe_key); state transitions update in place.
--
-- Additive migration. Safe to re-apply.

CREATE TABLE IF NOT EXISTS action_state (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  account_id      UUID REFERENCES accounts(id) ON DELETE CASCADE,
  dedupe_key      TEXT NOT NULL,             -- stable (trigger, ticker, slot_kind) tuple
  action_kind     TEXT NOT NULL,             -- BUY|SELL|TRIM|REDUCE_RISK|DEPLOY_CASH
  trigger         TEXT NOT NULL,
  ticker          TEXT,                      -- null for portfolio-wide actions
  target_slot_kind TEXT,
  magnitude_pct   NUMERIC,
  narrative       TEXT,
  alternatives    JSONB DEFAULT '[]'::jsonb,
  composite_zscore NUMERIC,
  priority        INTEGER NOT NULL DEFAULT 100,

  state           TEXT NOT NULL DEFAULT 'suggested',
                  -- 'suggested' | 'acted' | 'dismissed' | 'snoozed'
  snoozed_until   TIMESTAMPTZ,

  first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  acted_at        TIMESTAMPTZ,
  dismissed_at    TIMESTAMPTZ,
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),

  UNIQUE (user_id, dedupe_key)
);

CREATE INDEX IF NOT EXISTS idx_action_state_user_state
  ON action_state(user_id, state, last_seen_at DESC);

CREATE INDEX IF NOT EXISTS idx_action_state_account
  ON action_state(account_id) WHERE account_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_action_state_ticker
  ON action_state(ticker) WHERE ticker IS NOT NULL;

COMMENT ON TABLE action_state IS
  'PM advisor: per-user proposed actions with state machine (suggested → acted/dismissed/snoozed).';
COMMENT ON COLUMN action_state.dedupe_key IS
  'Stable identifier so re-proposing the same action (across runs) updates the same row.';
