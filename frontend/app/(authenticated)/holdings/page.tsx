import { HoldingsView } from "@/components/HoldingsView";
import { getPortfolioSnapshot } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function HoldingsPage() {
  const snapshot = await getPortfolioSnapshot().catch(() => null);
  if (!snapshot || !snapshot.positions?.length) {
    return (
      <div>
        <h1 className="text-xl font-semibold">Holdings</h1>
        <p className="mt-2 text-sm text-text-muted">No positions.</p>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-xl font-semibold">Holdings</h1>
      <p className="mt-1 text-sm text-text-muted">
        Target weights are absolute (ADR 011 rev 5). A target sum &lt; 100% surfaces cash headroom;
        &gt; 100% means rotate out of the lowest-conviction names.
      </p>
      <HoldingsView snapshot={snapshot} />
    </div>
  );
}
