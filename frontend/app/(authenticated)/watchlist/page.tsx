import { WatchlistTable } from "@/components/WatchlistTable";
import { listWatchlist } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function WatchlistPage() {
  const items = await listWatchlist().catch(() => []);
  return (
    <div>
      <h1 className="text-xl font-semibold">Watchlist</h1>
      <p className="mt-1 text-sm text-text-muted">
        Tier 2 — promoted by anomaly signals or user-added. Auto-prunes after 30 days.
      </p>
      <div className="mt-6">
        <WatchlistTable items={items} />
      </div>
    </div>
  );
}
