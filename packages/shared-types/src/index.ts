// Shared TypeScript types mirroring backend Pydantic models in
// backend/src/portfolio_intel/db/models.py and theses/schema.py.

export type Recommendation =
  | "STRONG_BUY"
  | "BUY"
  | "ADD"
  | "HOLD"
  | "WATCH"
  | "TRIM"
  | "SELL"
  | "STRONG_SELL"
  | "AVOID"
  | "SHORT_CANDIDATE"
  | "HEDGE_CANDIDATE"
  | "OPTIONS_CANDIDATE";

export type ThesisStatus = "current" | "stale" | "superseded" | "rejected";

export type TierLevel = "holding" | "watchlist" | "universe" | "dismissed";

export type AccountType =
  | "roth_ira"
  | "traditional_ira"
  | "taxable_brokerage"
  | "crypto"
  | "other";

export interface Citation {
  type: "sec_filing" | "news" | "earnings_transcript" | "analyst_report";
  url?: string;
  excerpt?: string;
  published_at?: string;
}

export interface Thesis {
  id: string;
  user_id: string;
  account_id: string;
  ticker: string;
  generated_at: string;
  model_used: string;
  factor_model_version?: string;
  trigger_reason?: string;
  recommendation: Recommendation;
  confidence?: number;
  factor_scores?: Record<string, number | null>;
  headline: string;
  bull_case: string;
  bear_case: string;
  narrative: string;
  thesis_break_conditions: string[];
  what_changed_since_last?: string | null;
  llm_disagreement?: string | null;
  key_metrics?: Record<string, number | string | null>;
  citations: Citation[];
  status: ThesisStatus;
}

export interface Position {
  id: string;
  account_id: string;
  ticker: string;
  shares: string;
  cost_basis?: string;
  target_weight_pct?: string;
  acquired_at?: string;
  notes?: string;
}

export interface Ticker {
  ticker: string;
  name?: string;
  sector?: string;
  industry?: string;
  market_cap_value?: number;
  is_etf?: boolean;
}

export interface FactorScore {
  ticker: string;
  computed_at: string;
  model_version: string;
  value_score?: number;
  quality_score?: number;
  growth_score?: number;
  momentum_score?: number;
  sentiment_score?: number;
  technical_score?: number;
  composite_zscore?: number;
  recommendation?: Recommendation;
  confidence?: number;
}

export interface AlertSent {
  id: string;
  ticker: string;
  alert_date: string;
  severity: "info" | "low" | "medium" | "high" | "critical";
  channel: "telegram" | "email" | "dashboard_only" | "sms";
  message: string;
  delivered: boolean;
  sent_at: string;
}

export interface UserProfile {
  user_id: string;
  themes?: Record<string, number>;
  risk_tolerance?: number;
  time_horizon?: string;
  max_single_position_pct?: number;
  max_sector_pct?: number;
  constraints?: string[];
}
