-- Local dev seed: only run after applying migrations 0001 and 0002.
-- This file is for LOCAL development only and never imported into production.

-- NOTE: real positions are intentionally NOT seeded here. Add your own holdings via the dashboard or API.

-- Pre-populate a few tickers so the dashboard has something to show pre-universe-seed.
INSERT INTO tickers (ticker, name, sector, industry, market_cap_value, in_universe, is_etf) VALUES
  ('PLTR', 'Palantir Technologies', 'Information Technology', 'Software', 250000000000, TRUE, FALSE),
  ('OKLO', 'Oklo Inc', 'Industrials', 'Nuclear', 8000000000, TRUE, FALSE),
  ('RKLB', 'Rocket Lab USA', 'Industrials', 'Aerospace & Defense', 20000000000, TRUE, FALSE),
  ('DKNG', 'DraftKings', 'Consumer Discretionary', 'Gaming', 18000000000, TRUE, FALSE),
  ('ASTS', 'AST SpaceMobile', 'Communication Services', 'Satellite Telecom', 5000000000, TRUE, FALSE),
  ('IONQ', 'IonQ Inc', 'Information Technology', 'Quantum Computing', 5000000000, TRUE, FALSE),
  ('VTI', 'Vanguard Total Stock Market ETF', NULL, NULL, NULL, TRUE, TRUE),
  ('SMH', 'VanEck Semiconductor ETF', NULL, NULL, NULL, TRUE, TRUE),
  ('XLK', 'Technology Select Sector SPDR', NULL, NULL, NULL, TRUE, TRUE),
  ('XLI', 'Industrials Select Sector SPDR', NULL, NULL, NULL, TRUE, TRUE),
  ('XLC', 'Communication Services Select Sector SPDR', NULL, NULL, NULL, TRUE, TRUE),
  ('SPY', 'SPDR S&P 500', NULL, NULL, NULL, TRUE, TRUE)
ON CONFLICT (ticker) DO NOTHING;
