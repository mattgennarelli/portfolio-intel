const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export async function apiFetch(path: string, opts: { method?: string; body?: any; token?: string } = {}) {
  const token = opts.token || process.env.PORTFOLIO_INTEL_DEV_TOKEN || "dev";
  const res = await fetch(`${API_BASE}${path}`, {
    method: opts.method || "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const listHoldings = () => apiFetch("/holdings");
export const getPortfolioSnapshot = (accountId?: string) =>
  apiFetch(`/portfolio/snapshot${accountId ? `?account_id=${accountId}` : ""}`);
export const getLivePrices = (accountId?: string) =>
  apiFetch(`/portfolio/live-prices${accountId ? `?account_id=${accountId}` : ""}`);
export const upsertHolding = (body: {
  account_id: string;
  ticker: string;
  shares: number | string;
  cost_basis?: number | string | null;
}) => apiFetch("/holdings", { method: "POST", body });
export const sellHolding = (body: {
  account_id: string;
  ticker: string;
  shares_sold: number | string;
  sell_price?: number | string | null;
}) => apiFetch("/holdings/sell", { method: "POST", body });
export const createTransaction = (body: {
  account_id: string;
  type: "deposit" | "withdraw" | "buy" | "sell";
  ticker?: string;
  shares?: number | string;
  price?: number | string;
  amount?: number | string;
  occurred_at?: string;
  notes?: string;
}) => apiFetch("/transactions", { method: "POST", body });
export const listTransactions = (accountId: string, limit = 500) =>
  apiFetch(`/transactions?account_id=${accountId}&limit=${limit}`);
export const getCandidates = (
  opts: { limit?: number; asset?: "stock" | "etf"; themeFilter?: boolean } = {},
) => {
  const p = new URLSearchParams();
  if (opts.limit) p.set("limit", String(opts.limit));
  if (opts.asset) p.set("asset", opts.asset);
  if (opts.themeFilter !== undefined) p.set("theme_filter", String(opts.themeFilter));
  const qs = p.toString();
  return apiFetch(`/portfolio/candidates${qs ? `?${qs}` : ""}`);
};
export const getThesis = (ticker: string) => apiFetch(`/theses/${ticker}`);
export const getThesisHistory = (ticker: string) => apiFetch(`/theses/${ticker}/history`);
export const listWatchlist = () => apiFetch("/watchlist");
export const listUniverse = (q: { sector?: string; search?: string } = {}) => {
  const p = new URLSearchParams();
  if (q.sector) p.set("sector", q.sector);
  if (q.search) p.set("search", q.search);
  return apiFetch(`/universe?${p.toString()}`);
};
export const getTicker = (ticker: string) => apiFetch(`/universe/${ticker}`);
export const getTickerDetail = (ticker: string) => apiFetch(`/universe/${ticker}/detail`);
export const getTickerAnomalies = (ticker: string) => apiFetch(`/universe/${ticker}/anomalies`);
export const listEvents = () => apiFetch("/events");
export const listAlerts = () => apiFetch("/alerts");

// Profile (IPS) — see backend/src/portfolio_intel/api/routes/profile.py
export const getProfile = () => apiFetch("/profile");
export const patchProfile = (body: {
  risk_tolerance?: number;
  time_horizon?: "short" | "medium" | "long";
  cash_floor_pct?: number;
  broad_anchor_pct?: number;
  defensive_floor_pct?: number;
  max_single_position_pct?: number;
  max_sector_pct?: number;
  themes?: Record<string, number>;
  constraints?: string[];
  reason?: string;
}) => apiFetch("/profile", { method: "PATCH", body });

// PM Advisor — see backend/src/portfolio_intel/api/routes/advisor.py
export const getAdvisorView = (accountId?: string) =>
  apiFetch(`/advisor/view${accountId ? `?account_id=${accountId}` : ""}`);
export const getAdvisorThesis = (ticker: string) =>
  apiFetch(`/advisor/thesis/${encodeURIComponent(ticker)}`);
export const generateAdvisorThesis = (ticker: string, accountId: string, triggerReason?: string) =>
  apiFetch(`/advisor/thesis/${encodeURIComponent(ticker)}/generate`, {
    method: "POST",
    body: { account_id: accountId, trigger_reason: triggerReason ?? null },
  });
export const updateActionState = (
  actionId: string,
  body: { state: "acted" | "dismissed" | "snoozed" | "suggested"; snooze_days?: number },
) => apiFetch(`/advisor/actions/${actionId}/state`, { method: "POST", body });
export const listAdvisorActions = (includeTerminal = false) =>
  apiFetch(`/advisor/actions${includeTerminal ? "?include_terminal=true" : ""}`);
export const getTopPicks = (opts: {
  sector?: string;
  cap?: string;
  asset?: "stock" | "etf" | "all";
  mode?: string;
  exclude_held?: boolean;
  limit?: number;
} = {}) => {
  const p = new URLSearchParams();
  if (opts.sector && opts.sector !== "all") p.set("sector", opts.sector);
  if (opts.cap && opts.cap !== "all") p.set("cap", opts.cap);
  if (opts.asset && opts.asset !== "all") p.set("asset", opts.asset);
  if (opts.mode) p.set("mode", opts.mode);
  if (opts.exclude_held !== undefined) p.set("exclude_held", String(opts.exclude_held));
  if (opts.limit) p.set("limit", String(opts.limit));
  return apiFetch(`/advisor/picks${p.toString() ? `?${p}` : ""}`);
};
export const getPicksFacets = () => apiFetch("/advisor/picks/facets");
