import Link from "next/link";

export function WatchlistTable({ items }: { items: any[] }) {
  if (!items?.length) {
    return <p className="text-sm text-text-muted">Watchlist is empty.</p>;
  }
  return (
    <div className="overflow-x-auto rounded border border-white/10">
      <table className="w-full text-sm">
        <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
          <tr>
            <th className="px-3 py-2">Ticker</th>
            <th className="px-3 py-2">Name</th>
            <th className="px-3 py-2">Sector</th>
            <th className="px-3 py-2">Promoted</th>
            <th className="px-3 py-2">Reason</th>
            <th className="px-3 py-2">Expires</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it) => (
            <tr key={`${it.user_id}:${it.account_id}:${it.ticker}`} className="border-t border-white/5">
              <td className="px-3 py-2 font-mono">
                <Link href={`/universe/${it.ticker}`} className="hover:text-accent-blue">
                  {it.ticker}
                </Link>
              </td>
              <td className="px-3 py-2 text-text-muted">{it.name || "—"}</td>
              <td className="px-3 py-2 text-text-muted">{it.sector || "—"}</td>
              <td className="px-3 py-2 text-text-muted">{new Date(it.promoted_at).toLocaleDateString()}</td>
              <td className="px-3 py-2 text-text-muted">{it.promoted_reason || "—"}</td>
              <td className="px-3 py-2 text-text-muted">{it.expires_at ? new Date(it.expires_at).toLocaleDateString() : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
