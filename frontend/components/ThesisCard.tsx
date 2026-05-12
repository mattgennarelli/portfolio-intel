import Link from "next/link";
import { RecommendationBadge } from "./RecommendationBadge";

export function ThesisCard({ thesis }: { thesis: any }) {
  return (
    <Link
      href={`/thesis/${thesis.ticker}`}
      className="block rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40"
    >
      <div className="flex items-center justify-between">
        <div className="font-mono text-sm">{thesis.ticker}</div>
        <RecommendationBadge value={thesis.recommendation} />
      </div>
      <p className="mt-2 text-sm">{thesis.headline}</p>
      <p className="mt-2 text-xs text-text-muted">
        Updated {new Date(thesis.generated_at).toLocaleDateString()} · model {thesis.model_used}
      </p>
    </Link>
  );
}
