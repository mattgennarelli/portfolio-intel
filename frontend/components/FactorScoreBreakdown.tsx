const GROUPS = [
  { key: "value_score", label: "Value" },
  { key: "quality_score", label: "Quality" },
  { key: "growth_score", label: "Growth" },
  { key: "momentum_score", label: "Momentum" },
  { key: "sentiment_score", label: "Sentiment" },
  { key: "technical_score", label: "Technical" },
];

function bar(score: number | null | undefined) {
  if (score == null) return <div className="h-1 w-full bg-white/5" />;
  const pct = Math.min(Math.abs(score) / 2, 1) * 50;
  const positive = score >= 0;
  return (
    <div className="relative h-1 w-full bg-white/5">
      <div
        className={`absolute top-0 h-1 ${positive ? "left-1/2 bg-accent-green" : "right-1/2 bg-accent-red"}`}
        style={{ width: `${pct}%` }}
      />
      <div className="absolute left-1/2 top-0 h-1 w-px bg-white/30" />
    </div>
  );
}

export function FactorScoreBreakdown({ scores }: { scores: Record<string, number | null> }) {
  const composite = scores.composite_zscore;
  return (
    <section className="rounded border border-white/10 bg-bg-card p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-xs uppercase text-text-muted">Factor breakdown</h3>
        <span className="font-mono text-xs">composite z: {composite != null ? composite.toFixed(2) : "—"}</span>
      </div>
      <ul className="mt-3 space-y-2">
        {GROUPS.map((g) => (
          <li key={g.key}>
            <div className="flex items-center justify-between text-xs">
              <span className="text-text-muted">{g.label}</span>
              <span className="font-mono">{scores[g.key] != null ? Number(scores[g.key]).toFixed(2) : "—"}</span>
            </div>
            {bar(scores[g.key])}
          </li>
        ))}
      </ul>
    </section>
  );
}
