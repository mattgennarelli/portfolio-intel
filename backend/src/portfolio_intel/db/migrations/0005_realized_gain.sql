-- Track cumulative realized $ gain on each position. Incremented atomically
-- when shares are sold. Lets the dashboard's Total return reflect gains from
-- closed shares even though we don't yet have a transactions log.

ALTER TABLE positions
  ADD COLUMN IF NOT EXISTS realized_gain DECIMAL NOT NULL DEFAULT 0;
