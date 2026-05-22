"use client";

import { useState } from "react";

import {
  generateAdvisorThesis,
  getAdvisorThesis,
  updateActionState,
} from "@/lib/api";
import { TopPicks } from "./TopPicks";

type Action = {
  kind: string;
  trigger: string;
  ticker: string | null;
  target_slot_kind: string | null;
  magnitude_pct: number;
  narrative: string;
  alternatives: string[];
  priority: number;
  composite_zscore: number | null;
};

type FilledSlot = {
  slot: {
    kind: string;
    target_weight_pct: number;
    picks_wanted: number;
    sector_hint: string | null;
    label: string;
    rationale: string;
  };
  picks: {
    ticker: string;
    score_rank: number;
    composite_zscore: number | null;
    reasoning: string;
  }[];
};

type AdvisorPayload = {
  user_id: string;
  account_id: string | null;
  regime: {
    regime: string;
    broad_trend: string;
    vol_regime: string;
    broad_50d_return_pct: number | null;
    broad_200d_return_pct: number | null;
    sectors: { ticker: string; sector: string; return_pct: number | null; bucket: string }[];
    notes: string[];
  };
  composition: {
    slots: { kind: string; target_weight_pct: number; sector_hint: string | null; label: string }[];
    cash_pct: number;
    regime_label: string;
    risk_tolerance: number;
    horizon: string;
    notes: string[];
  };
  model: {
    filled_slots: FilledSlot[];
    held_tickers: string[];
    notes: string[];
  };
  diff: {
    gaps: { slot: { kind: string }; target_weight_pct: number; current_weight_pct: number; shortfall_pct: number; recommended_picks: string[] }[];
    misfits: { ticker: string; current_weight_pct: number; reason: string }[];
    overlaps: { ticker: string; slot_kind: string; current_weight_pct: number; slot_target_weight_pct: number }[];
  };
  actions: Action[];
  portfolio_value: number;
  cash_balance: number;
  cash_weight_pct: number;
  persisted_action_ids: string[];
  positions: Position[];
};

type Position = {
  ticker: string;
  shares: number;
  price: number | null;
  market_value: number | null;
  current_weight_pct: number | null;
  composite_zscore: number | null;
  recommendation: string | null;
  is_etf: boolean;
  market_cap_bucket: string | null;
  cost_basis: number | null;
  unrealized_pct: number | null;
  unrealized_usd: number | null;
  thesis_headline: string | null;
};

const KIND_COLORS: Record<string, string> = {
  BUY: "bg-accent-green/20 text-accent-green",
  DEPLOY_CASH: "bg-accent-green/10 text-accent-green",
  SELL: "bg-accent-red/30 text-accent-red",
  TRIM: "bg-accent-amber/20 text-accent-amber",
  REDUCE_RISK: "bg-accent-amber/10 text-accent-amber",
  NO_ACTION: "bg-white/5 text-text-muted",
};

const REGIME_COLORS: Record<string, string> = {
  risk_on: "text-accent-green",
  neutral: "text-text",
  defensive: "text-accent-amber",
};

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v == null || Number.isNaN(v)) return "—";
  return `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%`;
}

function fmtUsd(v: number | null | undefined): string {
  if (v == null) return "—";
  return `$${v.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

function narrate(view: AdvisorPayload): string {
  const r = view.regime;
  const a = view.actions;
  const lines: string[] = [];
  const regimeWord =
    r.regime === "risk_on"
      ? "risk-on"
      : r.regime === "defensive"
      ? "defensive"
      : "neutral";
  lines.push(
    `Market is ${regimeWord} — broad trend ${r.broad_trend}, vol ${r.vol_regime}.`,
  );
  if (a.length === 0) {
    lines.push("Nothing requires action today. Composition matches your model within tolerance.");
  } else {
    const top = a.slice(0, 3);
    lines.push(`${a.length} action${a.length === 1 ? "" : "s"} on the board. Top: ${top.map((x) => x.kind + (x.ticker ? ` ${x.ticker}` : "")).join(", ")}.`);
  }
  if (view.cash_weight_pct > view.composition.cash_pct + 5) {
    lines.push(
      `Cash is ${view.cash_weight_pct.toFixed(1)}% (target ${view.composition.cash_pct.toFixed(1)}%) — deployable.`,
    );
  }
  return lines.join(" ");
}

export function AdvisorView({ initial }: { initial: AdvisorPayload }) {
  const [view, setView] = useState(initial);
  const [openTicker, setOpenTicker] = useState<string | null>(null);
  const [thesisCache, setThesisCache] = useState<Record<string, any>>({});
  const [generating, setGenerating] = useState<string | null>(null);

  async function openTickerThesis(ticker: string) {
    setOpenTicker(ticker);
    if (thesisCache[ticker]) return;
    try {
      const t = await getAdvisorThesis(ticker);
      setThesisCache((c) => ({ ...c, [ticker]: t }));
    } catch (e) {
      console.warn("thesis fetch failed", e);
    }
  }

  async function generateTickerThesis(ticker: string) {
    if (!view.account_id) return;
    setGenerating(ticker);
    try {
      const t = await generateAdvisorThesis(ticker, view.account_id, "user_clicked_tell_me_more");
      setThesisCache((c) => ({ ...c, [ticker]: t }));
    } catch (e) {
      console.warn("generate thesis failed", e);
    } finally {
      setGenerating(null);
    }
  }

  async function setActionState(actionId: string, state: "acted" | "dismissed" | "snoozed") {
    try {
      await updateActionState(actionId, { state, snooze_days: state === "snoozed" ? 7 : undefined });
    } catch (e) {
      console.warn("action state update failed", e);
    }
  }

  const totalValue = view.portfolio_value + view.cash_balance;
  const narration = narrate(view);

  return (
    <div className="space-y-6">
      {/* Portfolio health one-liner */}
      <section className="rounded border border-white/10 bg-bg-card p-4">
        <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2">
          <span className="text-2xl font-semibold">{fmtUsd(totalValue)}</span>
          <span className={`text-sm ${REGIME_COLORS[view.regime.regime] || "text-text"}`}>
            regime: {view.regime.regime}
          </span>
          <span className="text-sm text-text-muted">
            broad 200d {fmtPct(view.regime.broad_200d_return_pct)} · vol {view.regime.vol_regime}
          </span>
          <span className="text-sm text-text-muted">cash {fmtPct(view.cash_weight_pct, 1)} of {fmtPct(view.composition.cash_pct, 1)} target</span>
        </div>
        <p className="mt-3 text-sm text-text">{narration}</p>
      </section>

      {/* Action chips */}
      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Pending actions ({view.actions.length})
        </h2>
        {view.actions.length === 0 ? (
          <p className="mt-3 text-sm text-text-muted">No actions today. Silence is a valid PM call.</p>
        ) : (
          <ul className="mt-3 space-y-3">
            {view.actions.map((a, i) => {
              const persistedId = view.persisted_action_ids[i];
              return (
                <li key={i} className="rounded border border-white/5 bg-bg-subtle p-3">
                  <div className="flex flex-wrap items-baseline gap-2">
                    <span className={`rounded px-2 py-0.5 font-mono text-xs ${KIND_COLORS[a.kind] || "bg-white/5 text-text-muted"}`}>
                      {a.kind}
                    </span>
                    {a.ticker && (
                      <button
                        onClick={() => openTickerThesis(a.ticker!)}
                        className="font-mono text-sm font-semibold underline-offset-2 hover:underline"
                      >
                        {a.ticker}
                      </button>
                    )}
                    {a.magnitude_pct !== 0 && (
                      <span className="font-mono text-xs text-text-muted">
                        {a.magnitude_pct > 0 ? "+" : ""}{a.magnitude_pct.toFixed(1)}%
                      </span>
                    )}
                    <span className="text-xs uppercase tracking-wide text-text-muted">{a.trigger.replace(/_/g, " ")}</span>
                  </div>
                  <p className="mt-2 text-sm text-text">{a.narrative}</p>
                  {a.alternatives.length > 0 && (
                    <p className="mt-1 text-xs text-text-muted">
                      alternatives:{" "}
                      {a.alternatives.map((alt, idx) => (
                        <button
                          key={alt}
                          onClick={() => openTickerThesis(alt)}
                          className="font-mono underline-offset-2 hover:underline"
                        >
                          {alt}{idx < a.alternatives.length - 1 ? ", " : ""}
                        </button>
                      ))}
                    </p>
                  )}
                  {persistedId && (
                    <div className="mt-2 flex gap-2 text-xs">
                      <button
                        onClick={() => setActionState(persistedId, "acted")}
                        className="rounded border border-accent-green/30 px-2 py-1 text-accent-green hover:bg-accent-green/10"
                      >
                        Mark acted
                      </button>
                      <button
                        onClick={() => setActionState(persistedId, "snoozed")}
                        className="rounded border border-white/10 px-2 py-1 text-text-muted hover:bg-white/5"
                      >
                        Snooze 7d
                      </button>
                      <button
                        onClick={() => setActionState(persistedId, "dismissed")}
                        className="rounded border border-white/10 px-2 py-1 text-text-muted hover:bg-white/5"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* Top picks — the primary "what to buy" surface */}
      <TopPicks onTickerClick={openTickerThesis} />

      {/* Holdings */}
      <section>
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Holdings ({view.positions.length})
        </h2>
        {view.positions.length === 0 ? (
          <p className="mt-3 text-sm text-text-muted">No positions.</p>
        ) : (
          <div className="mt-3 overflow-x-auto rounded border border-white/10">
            <table className="w-full text-sm">
              <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
                <tr>
                  <th className="px-3 py-2">Ticker</th>
                  <th className="px-3 py-2 text-right">Shares</th>
                  <th className="px-3 py-2 text-right">Cost</th>
                  <th className="px-3 py-2 text-right">Price</th>
                  <th className="px-3 py-2 text-right">Value</th>
                  <th className="px-3 py-2 text-right">Return</th>
                  <th className="px-3 py-2 text-right">Weight</th>
                  <th className="px-3 py-2 text-right">Composite Z</th>
                  <th className="px-3 py-2">Stance</th>
                </tr>
              </thead>
              <tbody>
                {view.positions
                  .slice()
                  .sort((a, b) => (b.market_value ?? 0) - (a.market_value ?? 0))
                  .map((p) => {
                    const retColor =
                      p.unrealized_usd == null
                        ? "text-text-muted"
                        : p.unrealized_usd > 0
                        ? "text-accent-green"
                        : p.unrealized_usd < 0
                        ? "text-accent-red"
                        : "text-text";
                    return (
                      <tr key={p.ticker} className="border-t border-white/5 hover:bg-bg-card/50">
                        <td className="px-3 py-2 font-mono">
                          <button
                            onClick={() => openTickerThesis(p.ticker)}
                            className="font-semibold underline-offset-2 hover:underline"
                          >
                            {p.ticker}
                          </button>
                          {p.is_etf && (
                            <span className="ml-1 rounded bg-white/5 px-1 text-[10px] uppercase text-text-muted">
                              etf
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {p.shares.toFixed(p.shares < 10 ? 2 : 0)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-text-muted">
                          {p.cost_basis != null ? `$${p.cost_basis.toFixed(2)}` : "—"}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {p.price != null ? `$${p.price.toFixed(2)}` : "—"}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">{fmtUsd(p.market_value)}</td>
                        <td className={`px-3 py-2 text-right font-mono ${retColor}`}>
                          {p.unrealized_pct != null && p.unrealized_usd != null
                            ? `${fmtPct(p.unrealized_pct)} (${fmtUsd(p.unrealized_usd)})`
                            : "—"}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-text-muted">
                          {p.current_weight_pct != null ? `${p.current_weight_pct.toFixed(1)}%` : "—"}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {p.composite_zscore != null ? (
                            <span className={p.composite_zscore > 0 ? "text-accent-green" : "text-accent-red"}>
                              {p.composite_zscore > 0 ? "+" : ""}{p.composite_zscore.toFixed(2)}
                            </span>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="px-3 py-2 text-xs">
                          {p.recommendation ? (
                            <span className="rounded bg-white/5 px-2 py-0.5 font-mono uppercase text-text">
                              {p.recommendation}
                            </span>
                          ) : "—"}
                        </td>
                      </tr>
                    );
                  })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Sector momentum — explains WHY the composition sector slots picked what they did */}
      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Sector momentum (90d) — drives sector-slot selection
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase tracking-wide text-text-muted">
              <tr className="border-b border-white/5">
                <th className="py-1 text-left font-medium">Sector</th>
                <th className="py-1 text-left font-medium">ETF</th>
                <th className="py-1 text-right font-medium">90d return</th>
                <th className="py-1 text-left font-medium">Bucket</th>
              </tr>
            </thead>
            <tbody>
              {view.regime.sectors
                .slice()
                .sort((a, b) => (b.return_pct ?? -1e9) - (a.return_pct ?? -1e9))
                .map((s) => (
                  <tr key={s.ticker} className="border-b border-white/5">
                    <td className="py-1.5">{s.sector}</td>
                    <td className="py-1.5 font-mono text-text-muted">{s.ticker}</td>
                    <td className="py-1.5 text-right font-mono">
                      {s.return_pct != null ? (
                        <span className={s.return_pct >= 0 ? "text-accent-green" : "text-accent-red"}>
                          {s.return_pct >= 0 ? "+" : ""}{s.return_pct.toFixed(1)}%
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-1.5">
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] uppercase ${
                          s.bucket === "top"
                            ? "bg-accent-green/10 text-accent-green"
                            : s.bucket === "bottom"
                            ? "bg-accent-red/10 text-accent-red"
                            : "bg-white/5 text-text-muted"
                        }`}
                      >
                        {s.bucket}
                      </span>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-text-muted">
          Sector slot hints prefer top-bucket sectors, with user themes (from /profile)
          getting priority among them. Bottom-bucket sectors are skipped.
        </p>
      </section>

      {/* Model composition */}
      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Model composition · risk tolerance {view.composition.risk_tolerance}, horizon {view.composition.horizon}
        </h2>
        <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {view.model.filled_slots.map((fs, i) => (
            <li key={i} className="rounded border border-white/5 bg-bg-subtle p-3">
              <div className="flex items-baseline justify-between">
                <span className="text-sm font-medium">{fs.slot.label || fs.slot.kind}</span>
                <span className="font-mono text-xs text-text-muted">{fs.slot.target_weight_pct.toFixed(1)}%</span>
              </div>
              {fs.slot.rationale && (
                <p className="mt-1 text-xs text-text-muted">{fs.slot.rationale}</p>
              )}
              {fs.picks.length > 0 && (
                <p className="mt-2 text-xs">
                  {fs.picks.map((p, idx) => (
                    <button
                      key={p.ticker}
                      onClick={() => openTickerThesis(p.ticker)}
                      className="font-mono underline-offset-2 hover:underline"
                    >
                      {p.ticker}{idx < fs.picks.length - 1 ? " · " : ""}
                    </button>
                  ))}
                </p>
              )}
            </li>
          ))}
        </ul>
      </section>

      {/* Thesis drawer */}
      {openTicker && (
        <div className="fixed inset-y-0 right-0 z-40 w-full max-w-md overflow-y-auto border-l border-white/10 bg-bg-card p-6 shadow-xl">
          <div className="flex items-baseline justify-between">
            <h3 className="font-mono text-lg font-semibold">{openTicker}</h3>
            <button
              onClick={() => setOpenTicker(null)}
              className="text-sm text-text-muted hover:text-text"
            >
              ×
            </button>
          </div>
          <ThesisCard
            ticker={openTicker}
            view={thesisCache[openTicker]}
            onGenerate={() => generateTickerThesis(openTicker)}
            generating={generating === openTicker}
          />
        </div>
      )}
    </div>
  );
}

function ThesisCard({
  ticker,
  view,
  onGenerate,
  generating,
}: {
  ticker: string;
  view: any;
  onGenerate: () => void;
  generating: boolean;
}) {
  if (!view) {
    return <p className="mt-4 text-sm text-text-muted">Loading…</p>;
  }
  return (
    <div className="mt-4 space-y-3 text-sm">
      <p>{view.lead}</p>
      <p>
        <span className="font-semibold">Stance:</span>{" "}
        <span className="font-mono">{view.stance}</span>
        {view.composite_zscore != null && (
          <span className="text-text-muted"> · composite z {view.composite_zscore.toFixed(2)}σ</span>
        )}
      </p>
      <p className="text-text-muted">{view.factor_reasoning}</p>
      {view.source === "cached" || view.source === "generated" ? (
        <div className="space-y-2 border-t border-white/10 pt-3">
          {view.headline && <p className="font-medium">{view.headline}</p>}
          {view.bull_case && (
            <p>
              <span className="font-semibold">Bull:</span> {view.bull_case}
            </p>
          )}
          {view.bear_case && (
            <p>
              <span className="font-semibold">Bear:</span> {view.bear_case}
            </p>
          )}
          {view.narrative && <p className="text-text-muted">{view.narrative}</p>}
        </div>
      ) : (
        <button
          onClick={onGenerate}
          disabled={generating}
          className="rounded border border-white/10 px-3 py-2 text-xs hover:bg-white/5 disabled:opacity-50"
        >
          {generating ? "Generating…" : "Generate full thesis (single LLM call)"}
        </button>
      )}
    </div>
  );
}
