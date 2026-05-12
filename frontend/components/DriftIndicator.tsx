export function DriftIndicator({ driftPp }: { driftPp?: number | null }) {
  if (driftPp == null) return <span className="text-text-muted">—</span>;
  const sign = driftPp >= 0 ? "+" : "";
  const color = Math.abs(driftPp) >= 5 ? "text-accent-amber" : "text-text";
  return <span className={`font-mono ${color}`}>{sign}{driftPp.toFixed(1)}pp</span>;
}
