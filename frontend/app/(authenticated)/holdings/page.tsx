import { HoldingsTable } from "@/components/HoldingsTable";
import { listHoldings } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function HoldingsPage() {
  const holdings = await listHoldings().catch(() => []);
  return (
    <div>
      <h1 className="text-xl font-semibold">Holdings</h1>
      <p className="mt-1 text-sm text-text-muted">
        Tier 1 — multi-account aware. Drift and recommendation changes appear here.
      </p>
      <div className="mt-6">
        <HoldingsTable holdings={holdings} />
      </div>
    </div>
  );
}
