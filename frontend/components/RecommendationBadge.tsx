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

export function RecommendationBadge({ value }: { value: string }) {
  const color = COLOR_BY[value] || "bg-white/5 text-text-muted";
  return (
    <span className={`rounded px-2 py-0.5 font-mono text-xs ${color}`}>{value}</span>
  );
}
