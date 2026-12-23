/**
 * Read-only stand-in for the backend, used when NEXT_PUBLIC_DEMO_MODE=true.
 *
 * Serves the JSON written by backend/scripts/demo_export.py. Nothing here
 * talks to a network, a database or a model, and every write is refused.
 */

async function load(name: string): Promise<any> {
  return (await import(`../demo-data/${name}.json`)).default;
}

function tickerSegment(raw: string): string {
  const ticker = decodeURIComponent(raw).toUpperCase();
  if (!/^[A-Z0-9-]{1,10}$/.test(ticker)) throw new Error("404 Not Found");
  return ticker;
}

async function picks(params: URLSearchParams) {
  const mode = params.get("mode") || "composite";
  const scope = params.get("exclude_held") === "false" ? "all" : "unheld";
  const sector = params.get("sector");
  const cap = params.get("cap");
  const asset = params.get("asset");
  const ranked: any[] = (await load("picks"))[`${mode}:${scope}`] || [];
  // Same filters the API applies in SQL; the stored list is already ordered.
  const matches = ranked.filter(
    (p) =>
      (!sector || p.sector === sector) &&
      (!cap || p.market_cap_bucket === cap) &&
      (!asset || p.is_etf === (asset === "etf")),
  );
  return { picks: matches.slice(0, Number(params.get("limit")) || 20) };
}

async function universe(params: URLSearchParams) {
  const sector = params.get("sector");
  const search = (params.get("search") || "").toLowerCase();
  const all = await load("universe");
  const items = all.items.filter(
    (t: any) =>
      (!sector || t.sector === sector) &&
      (!search || t.ticker.toLowerCase().includes(search) || (t.name || "").toLowerCase().includes(search)),
  );
  return { ...all, items };
}

export async function demoFetch(path: string, method: string): Promise<any> {
  if (method !== "GET") throw new Error("403 The demo is read-only");

  const url = new URL(path, "http://demo.invalid");
  const [root, second, third] = url.pathname.split("/").filter(Boolean);

  switch (root) {
    case "advisor":
      if (second === "view") return load("advisor-view");
      if (second === "picks") return third === "facets" ? load("picks-facets") : picks(url.searchParams);
      if (second === "thesis") return load(`drawer/${tickerSegment(third)}`);
      break;
    case "portfolio":
      if (second === "snapshot") return load("portfolio-snapshot");
      if (second === "live-prices") return { prices: {} };
      break;
    case "transactions":
      return load("transactions");
    case "profile":
      return load("profile");
    case "universe":
      if (!second) return universe(url.searchParams);
      if (third === "detail") return load(`detail/${tickerSegment(second)}`);
      break;
    case "theses": {
      const stored = await load(`theses/${tickerSegment(second)}`);
      return third === "history" ? stored.history : stored.current;
    }
  }
  throw new Error("404 Not Found");
}
