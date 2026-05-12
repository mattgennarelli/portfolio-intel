import { ThesisDetail } from "@/components/ThesisDetail";
import { getThesis, getThesisHistory } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function ThesisPage({ params }: { params: Promise<{ ticker: string }> }) {
  const { ticker } = await params;
  const [current, history] = await Promise.all([
    getThesis(ticker).catch(() => null),
    getThesisHistory(ticker).catch(() => []),
  ]);
  return (
    <div>
      <h1 className="text-xl font-semibold">{ticker.toUpperCase()}</h1>
      <p className="mt-1 text-sm text-text-muted">Thesis viewer</p>
      <div className="mt-6">
        {current ? <ThesisDetail thesis={current} /> : <p className="text-text-muted">No current thesis.</p>}
      </div>
      {history.length > 1 ? (
        <div className="mt-10">
          <h2 className="text-base font-semibold">History</h2>
          <ul className="mt-3 space-y-1 text-sm">
            {history.map((t: any) => (
              <li key={t.id} className="text-text-muted">
                {new Date(t.generated_at).toLocaleDateString()} — {t.recommendation} · {t.headline}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
