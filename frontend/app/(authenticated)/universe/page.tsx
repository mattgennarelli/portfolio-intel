import { UniverseExplorer } from "@/components/UniverseExplorer";
import { listUniverse } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function UniversePage({
  searchParams,
}: {
  searchParams: Promise<{ sector?: string; search?: string }>;
}) {
  const { sector, search } = await searchParams;
  const data = await listUniverse({ sector, search }).catch(() => ({ items: [] }));
  return (
    <div>
      <h1 className="text-xl font-semibold">Universe</h1>
      <p className="mt-1 text-sm text-text-muted">
        Tier 3 — ~3000 names scanned 4-hourly for anomalies. Click through for details.
      </p>
      <div className="mt-6">
        <UniverseExplorer items={data.items || []} sector={sector} search={search} />
      </div>
    </div>
  );
}
