"""Static constants — sector ETF map, material event filters, anomaly thresholds."""

from __future__ import annotations

# Sector → primary tracking ETF (used for shadow-mode forward return comparison)
SECTOR_ETF_MAP: dict[str, str] = {
    "Information Technology": "XLK",
    "Communication Services": "XLC",
    "Consumer Discretionary": "XLY",
    "Consumer Staples": "XLP",
    "Energy": "XLE",
    "Financials": "XLF",
    "Health Care": "XLV",
    "Industrials": "XLI",
    "Materials": "XLB",
    "Real Estate": "XLRE",
    "Utilities": "XLU",
}
DEFAULT_SECTOR_ETF = "SPY"

# 8-K item types deemed material — see SEC Form 8-K instructions
MATERIAL_8K_ITEMS: set[str] = {
    "1.01",  # Entry into a Material Definitive Agreement
    "1.02",  # Termination of a Material Definitive Agreement
    "2.01",  # Completion of Acquisition or Disposition of Assets
    "2.02",  # Results of Operations and Financial Condition
    "2.05",  # Costs Associated with Exit or Disposal Activities
    "4.01",  # Changes in Registrant's Certifying Accountant
    "5.02",  # Departure of Directors or Certain Officers / Election of Directors
    "8.01",  # Other Events (when material — must be qualified by review)
}

# Anomaly z-score thresholds (initial; tuned with production data)
ANOMALY_THRESHOLDS: dict[str, float] = {
    "price_return": 3.0,
    "volume": 3.0,
    "news_count_24h": 2.5,
    "social_mention_count": 3.0,
    "gdelt_mention_volume": 3.0,
    "google_trends": 2.5,
}

# Days of history required before a baseline is considered established
ANOMALY_BASELINE_MIN_DAYS = 30

# Tier 3 → Tier 2 promotion: minimum distinct anomaly types in one scan
PROMOTION_MIN_SIGNAL_COUNT = 2

# Tier 2 watchlist TTL on auto-promotion
TIER2_TTL_DAYS = 30

# Recommendation buckets in z-score order
RECOMMENDATION_BUCKETS_ORDER = [
    "STRONG_SELL",
    "SELL",
    "TRIM",
    "AVOID",
    "HOLD",
    "WATCH",
    "ADD",
    "BUY",
    "STRONG_BUY",
]

# Confidence tertile thresholds for surfaced labels
CONFIDENCE_LOW_HIGH = (0.4, 0.7)

# Single-day price move threshold (%) that triggers a price_anomaly event for Tier 1/2
TIER1_PRICE_MOVE_TRIGGER_PCT = 15.0

# Insider sale threshold for material event (% of insider's reported holdings)
INSIDER_SALE_MATERIAL_PCT = 5.0

# Drift threshold (percentage points) above which a drift_alert fires
DRIFT_ALERT_PCT = 5.0

# Floor: minimum days between thesis regenerations regardless of triggers
THESIS_REGENERATION_FLOOR_DAYS = 90

# Same-ticker alert suppression window (days) unless event types change
ALERT_SUPPRESSION_DAYS = 3
