import { ThesisDetail } from "@/components/ThesisDetail";
import { getThesis } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function HoldingDetail({ params }: { params: Promise<{ ticker: string }> }) {
  const { ticker } = await params;
  const thesis = await getThesis(ticker).catch(() => null);
  return (
    <div>
      <h1 className="text-xl font-semibold">{ticker.toUpperCase()}</h1>
      <div className="mt-4">
        {thesis ? <ThesisDetail thesis={thesis} /> : <p className="text-text-muted">No current thesis.</p>}
      </div>
    </div>
  );
}
