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
export const getTickerAnomalies = (ticker: string) => apiFetch(`/universe/${ticker}/anomalies`);
export const listEvents = () => apiFetch("/events");
export const listAlerts = () => apiFetch("/alerts");
