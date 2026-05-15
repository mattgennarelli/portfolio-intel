const COLOR_BY: Record<string, string> = {
  STRONG_BUY: "bg-accent-green/20 text-accent-green",
  BUY: "bg-accent-green/10 text-accent-green",
  ADD: "bg-accent-green/10 text-accent-green",
  HOLD: "bg-white/10 text-text",
  WATCH: "bg-white/10 text-text-muted",
  TRIM: "bg-accent-amber/10 text-accent-amber",
  SELL: "bg-accent-red/20 text-accent-red",
  STRONG_SELL: "bg-accent-red/30 text-accent-red",
  AVOID: "bg-accent-red/10 text-accent-red",
};

const ACTIONABLE = new Set(["STRONG_BUY", "BUY", "ADD", "TRIM", "SELL", "STRONG_SELL"]);

function actionLabel(rec: string, shareDelta: number | null | undefined): string {
  if (!ACTIONABLE.has(rec) || shareDelta == null) return rec;
  const abs = Math.abs(shareDelta);
  const shares = abs >= 10 ? abs.toFixed(0) : abs.toFixed(1);
  return `${rec} ${shares} shares`;
}

export function RecommendationBadge({
  value,
  shareDelta,
}: {
  value: string;
  shareDelta?: number | null;
}) {
  const color = COLOR_BY[value] || "bg-white/5 text-text-muted";
  const label = actionLabel(value, shareDelta);
  return (
    <span className={`inline-block rounded px-2 py-0.5 font-mono text-xs ${color}`}>{label}</span>
  );
}
