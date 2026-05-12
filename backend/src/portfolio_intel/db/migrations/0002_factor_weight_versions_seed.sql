-- ============================================================================
-- 0002_factor_weight_versions_seed.sql
-- Seed the v0 hand-tuned factor weights as the active version.
-- See ADRs/002-factor-engine-hand-tuned-v0-ml-v1.md and docs/factor-methodology.md.
-- ============================================================================

INSERT INTO factor_weight_versions (
  version_name,
  description,
  weights,
  is_active,
  trained_on
) VALUES (
  'v0_handtuned_2026_05',
  'Initial hand-tuned weights informed by Fama-French five-factor, AQR Quality Minus Junk, Jegadeesh-Titman momentum literature. Pending shadow-mode validation.',
  jsonb_build_object(
    'groups', jsonb_build_object(
      'value',     0.20,
      'quality',   0.20,
      'growth',    0.15,
      'momentum',  0.20,
      'sentiment', 0.15,
      'technical', 0.10
    ),
    'subfactors', jsonb_build_object(
      'value', jsonb_build_object(
        'pe_ttm', 0.25,
        'ps_ttm', 0.20,
        'pb', 0.15,
        'ev_ebitda', 0.20,
        'fcf_yield', 0.20
      ),
      'quality', jsonb_build_object(
        'roe', 0.20,
        'roa', 0.15,
        'gross_margin', 0.20,
        'gross_margin_trend_3yr', 0.15,
        'debt_to_equity', 0.15,
        'interest_coverage', 0.15
      ),
      'growth', jsonb_build_object(
        'revenue_growth_ttm', 0.30,
        'revenue_cagr_3yr', 0.30,
        'eps_growth_ttm', 0.20,
        'fcf_growth_ttm', 0.20
      ),
      'momentum', jsonb_build_object(
        'return_12_1', 0.50,
        'price_vs_200ma', 0.30,
        'return_6m', 0.20
      ),
      'sentiment', jsonb_build_object(
        'analyst_eps_revision_90d', 0.40,
        'pt_change_90d', 0.30,
        'short_interest_trend', 0.30
      ),
      'technical', jsonb_build_object(
        'rsi_14', 0.25,
        'distance_52w_high', 0.30,
        'distance_52w_low', 0.20,
        'bollinger_position', 0.25
      )
    )
  ),
  TRUE,
  'literature priors only'
);
