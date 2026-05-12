import { getTicker, getTickerAnomalies } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function UniverseTickerDetail({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  const [info, anomalies] = await Promise.all([
    getTicker(ticker).catch(() => null),
    getTickerAnomalies(ticker).catch(() => []),
  ]);
  return (
    <div>
      <h1 className="text-xl font-semibold">{ticker.toUpperCase()}</h1>
      {info ? (
        <p className="mt-2 text-sm text-text-muted">
          {info.name} — {info.sector} / {info.industry}
        </p>
      ) : null}
      <h2 className="mt-8 text-base font-semibold">Recent anomalies</h2>
      <ul className="mt-3 space-y-2">
        {anomalies.map((a: any) => (
          <li key={a.id} className="rounded border border-white/10 bg-bg-card p-3 text-sm">
            <div className="text-text-muted">{new Date(a.scan_at).toLocaleString()}</div>
            <pre className="mt-1 overflow-x-auto text-xs">{JSON.stringify(a.signals, null, 2)}</pre>
          </li>
        ))}
        {!anomalies.length && <li className="text-sm text-text-muted">No anomalies recorded.</li>}
      </ul>
    </div>
  );
}
