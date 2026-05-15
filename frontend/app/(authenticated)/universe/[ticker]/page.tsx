import { getTickerDetail, getThesis } from "@/lib/api";
import { TickerDetail } from "@/components/TickerDetail";

export const dynamic = "force-dynamic";

export default async function UniverseTickerDetail({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  const upper = ticker.toUpperCase();
  const [detail, thesis] = await Promise.all([
    getTickerDetail(upper).catch(() => null),
    getThesis(upper).catch(() => null),
  ]);

  if (!detail) {
    return (
      <div>
        <h1 className="font-mono text-2xl font-semibold">{upper}</h1>
        <p className="mt-2 text-sm text-text-muted">Not in universe.</p>
      </div>
    );
  }
  return <TickerDetail detail={detail} thesis={thesis} />;
}
