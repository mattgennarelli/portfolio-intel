import { usd, pct } from "@/lib/format";

export function PortfolioOverview({ totalValue, dayChange }: { totalValue?: number; dayChange?: number }) {
  return (
    <div className="rounded border border-white/10 bg-bg-card p-4">
      <h2 className="text-xs uppercase text-text-muted">Portfolio</h2>
      <p className="mt-2 text-2xl font-semibold">{usd(totalValue)}</p>
      <p className="mt-1 text-sm text-text-muted">today: {pct(dayChange)}</p>
    </div>
  );
}
