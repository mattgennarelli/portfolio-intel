-- 0010_backfill_market_cap_bucket.sql
--
-- Data backfill: `market_cap_bucket` was NULL for 99.8% of stocks even though
-- `market_cap_value` was populated for all of them. Without the bucket, the PM
-- advisor's slot-filling couldn't distinguish mega/large from small/micro and
-- the individual_core slot drew from a pool of 6 names (all of them user
-- holdings). With the bucket populated, the pool grows to ~970 names.
--
-- Idempotent: only touches rows where market_cap_bucket IS NULL.

UPDATE tickers
SET market_cap_bucket = CASE
    WHEN market_cap_value >= 200000000000 THEN 'mega'
    WHEN market_cap_value >= 10000000000  THEN 'large'
    WHEN market_cap_value >= 2000000000   THEN 'mid'
    WHEN market_cap_value >= 300000000    THEN 'small'
    WHEN market_cap_value IS NOT NULL     THEN 'micro'
END
WHERE market_cap_bucket IS NULL AND market_cap_value IS NOT NULL;
