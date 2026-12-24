"use client";

import { useState } from "react";
import { ConvictionEditor } from "./ConvictionEditor";
import { FactorScoreBreakdown } from "./FactorScoreBreakdown";
import { RecommendationBadge } from "./RecommendationBadge";
import { Help, STOCK_RATING_HELP, ThesisDisclaimer } from "./Explainers";
import { DEMO_MODE } from "@/lib/demo-mode";

export function ThesisDetail({ thesis }: { thesis: any }) {
  const [regenerating, setRegenerating] = useState(false);

  async function regenerate() {
    setRegenerating(true);
    try {
      await fetch("/api/theses/regenerate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker: thesis.ticker, account_id: thesis.account_id }),
      });
    } finally {
      setRegenerating(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex items-start justify-between gap-4 rounded border border-white/10 bg-bg-card p-4">
        <div>
          <div className="flex items-center gap-3">
            <span className="text-xs text-text-muted">Stock rating when written</span>
            <RecommendationBadge value={thesis.recommendation} />
            <span className="text-xs text-text-muted">confidence: {Math.round((thesis.confidence || 0) * 100)}%</span>
            <span className="text-xs text-text-muted">model: {thesis.factor_model_version}</span>
          </div>
          <Help text={STOCK_RATING_HELP} />
          <h2 className="mt-3 text-lg font-semibold">{thesis.headline}</h2>
          <p className="mt-2 text-xs text-text-muted">
            Generated {new Date(thesis.generated_at).toLocaleString()} · {thesis.trigger_reason || "scheduled"}
          </p>
        </div>
        {DEMO_MODE ? null : (
          <button
            onClick={regenerate}
            disabled={regenerating}
            className="rounded border border-white/10 px-3 py-2 text-xs hover:border-accent-blue/40 disabled:opacity-50"
          >
            {regenerating ? "Queued…" : "Regenerate (Opus)"}
          </button>
        )}
      </header>

      {thesis.factor_scores ? <FactorScoreBreakdown scores={thesis.factor_scores} /> : null}

      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <h3 className="text-xs uppercase text-text-muted">Bull case</h3>
          <p className="mt-2 text-sm">{thesis.bull_case}</p>
        </div>
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <h3 className="text-xs uppercase text-text-muted">Bear case</h3>
          <p className="mt-2 text-sm">{thesis.bear_case}</p>
        </div>
      </section>

      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h3 className="text-xs uppercase text-text-muted">Narrative</h3>
        <p className="mt-2 whitespace-pre-wrap text-sm">{thesis.narrative}</p>
      </section>

      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h3 className="text-xs uppercase text-text-muted">Thesis-break conditions</h3>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
          {thesis.thesis_break_conditions?.map((c: string, i: number) => (
            <li key={i}>{c}</li>
          ))}
        </ul>
      </section>

      {thesis.what_changed_since_last ? (
        <section className="rounded border border-accent-amber/30 bg-bg-card p-4">
          <h3 className="text-xs uppercase text-accent-amber">What changed</h3>
          <p className="mt-2 text-sm">{thesis.what_changed_since_last}</p>
        </section>
      ) : null}

      {thesis.llm_disagreement ? (
        <section className="rounded border border-accent-red/30 bg-bg-card p-4">
          <h3 className="text-xs uppercase text-accent-red">LLM disagrees with factor model</h3>
          <p className="mt-2 text-sm">{thesis.llm_disagreement}</p>
        </section>
      ) : null}

      <ThesisDisclaimer />

      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h3 className="text-xs uppercase text-text-muted">Sources given to the model</h3>
        <p className="mt-1 text-xs text-text-muted">
          Headlines, plus form type, date and link for SEC filings. The model did not read the filings.
        </p>
        <ul className="mt-2 space-y-2 text-sm">
          {thesis.citations?.map((c: any, i: number) => (
            <li key={i}>
              <a href={c.url} target="_blank" rel="noreferrer" className="text-accent-blue hover:underline">
                [{c.type}] {c.published_at}
              </a>
              {c.excerpt && <div className="mt-1 text-text-muted">{c.excerpt}</div>}
            </li>
          ))}
        </ul>
      </section>

      {DEMO_MODE ? null : (
        <ConvictionEditor ticker={thesis.ticker} initialOverride={thesis.user_thesis_overlay} />
      )}
    </div>
  );
}
