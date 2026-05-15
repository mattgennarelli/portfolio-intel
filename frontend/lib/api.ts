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
