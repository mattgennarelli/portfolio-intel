-- 0009_ips_profile.sql — IPS-style composition inputs.
--
-- Adds the three "floor" fields the PM advisor composition v2 reads. Defaults
-- to 0 so users who haven't set an IPS get a pure RT-driven allocation.
--
-- Additive migration. Safe to re-apply.

ALTER TABLE user_profiles
  ADD COLUMN IF NOT EXISTS cash_floor_pct       NUMERIC(5,2) NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS broad_anchor_pct     NUMERIC(5,2) NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS defensive_floor_pct  NUMERIC(5,2) NOT NULL DEFAULT 0;

COMMENT ON COLUMN user_profiles.cash_floor_pct IS
  'IPS floor: minimum cash position. PM advisor never recommends below this.';
COMMENT ON COLUMN user_profiles.broad_anchor_pct IS
  'IPS floor: required broad-market ETF anchor (VTI/VOO/etc.).';
COMMENT ON COLUMN user_profiles.defensive_floor_pct IS
  'IPS floor: required low-vol/dividend ETF allocation.';
