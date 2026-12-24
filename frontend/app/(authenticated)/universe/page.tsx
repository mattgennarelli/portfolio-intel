import { UniverseExplorer } from "@/components/UniverseExplorer";
import { listUniverse } from "@/lib/api";
import { DEMO_MODE } from "@/lib/demo-mode";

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
        {DEMO_MODE
          ? `${data.items?.length ?? 0} stocks and ETFs in the demo universe. Click through for details.`
          : "Every ticker the factor engine scores. Click through for details."}
      </p>
      <div className="mt-6">
        <UniverseExplorer items={data.items || []} sector={sector} search={search} />
      </div>
    </div>
  );
}
