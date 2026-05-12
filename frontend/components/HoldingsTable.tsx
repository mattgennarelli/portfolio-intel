import Link from "next/link";
import { RecommendationBadge } from "./RecommendationBadge";

export function HoldingsTable({ holdings }: { holdings: any[] }) {
  if (!holdings?.length) {
    return <p className="text-sm text-text-muted">No positions. Add one in Settings → Holdings.</p>;
  }
  return (
    <div className="overflow-x-auto rounded border border-white/10">
      <table className="w-full text-sm">
        <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
          <tr>
            <th className="px-3 py-2">Ticker</th>
            <th className="px-3 py-2">Account</th>
            <th className="px-3 py-2 text-right">Shares</th>
            <th className="px-3 py-2 text-right">Cost basis</th>
            <th className="px-3 py-2 text-right">Target wt</th>
            <th className="px-3 py-2">Recommendation</th>
          </tr>
        </thead>
        <tbody>
          {holdings.map((h) => (
            <tr key={h.id} className="border-t border-white/5 hover:bg-bg-card/50">
              <td className="px-3 py-2 font-mono">
                <Link href={`/holdings/${h.ticker}`} className="hover:text-accent-blue">
                  {h.ticker}
                </Link>
              </td>
              <td className="px-3 py-2 text-text-muted">{h.account_name || "—"}</td>
              <td className="px-3 py-2 text-right">{Number(h.shares).toLocaleString()}</td>
              <td className="px-3 py-2 text-right">{h.cost_basis ? `$${Number(h.cost_basis).toFixed(2)}` : "—"}</td>
              <td className="px-3 py-2 text-right">{h.target_weight_pct ? `${Number(h.target_weight_pct).toFixed(1)}%` : "—"}</td>
              <td className="px-3 py-2">
                {h.recommendation ? <RecommendationBadge value={h.recommendation} /> : <span className="text-text-muted">—</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
