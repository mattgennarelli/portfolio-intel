"use client";

import { useState } from "react";

import {
  generateAdvisorThesis,
  getAdvisorThesis,
  updateActionState,
} from "@/lib/api";
import { TopPicks } from "./TopPicks";
import { DEMO_MODE } from "@/lib/demo-mode";
import { Help, PORTFOLIO_ACTION_HELP, STOCK_RATING_HELP, ThesisDisclaimer } from "./Explainers";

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
    recommendation: string | null;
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
  pick_prices: Record<string, number>;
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

  // Holdings carry the rating for their holder; anything else has the stored one.
  const ratingOf = (ticker: string): string | null | undefined =>
    view.positions.find((p) => p.ticker === ticker)?.recommendation ??
    view.model.filled_slots.flatMap((fs) => fs.picks).find((p) => p.ticker === ticker)?.recommendation;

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
          <span className="text-sm text-text-muted">cash {view.cash_weight_pct.toFixed(1)}% of {view.composition.cash_pct.toFixed(1)}% target</span>
        </div>
        <p className="mt-3 text-sm text-text">{narration}</p>
      </section>

      {/* Action chips */}
      <section className="rounded border border-white/10 bg-bg-card p-4">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Portfolio actions ({view.actions.length})
        </h2>
        <Help text={PORTFOLIO_ACTION_HELP} />
        <Help text={STOCK_RATING_HELP} />
        {view.actions.length === 0 ? (
          <p className="mt-3 text-sm text-text-muted">No actions today. Silence is a valid PM call.</p>
        ) : (
          <ul className="mt-3 space-y-3">
            {view.actions.map((a, i) => {
              const persistedId = view.persisted_action_ids[i];
              const totalValue = view.portfolio_value + view.cash_balance;
              const dollarDelta = (a.magnitude_pct / 100) * totalValue;
              const heldPrice = a.ticker
                ? view.positions.find((p) => p.ticker === a.ticker)?.price ?? null
                : null;
              const pickPrice = a.ticker ? view.pick_prices?.[a.ticker] ?? null : null;
              const posPrice = heldPrice ?? pickPrice;
              const shareDelta = posPrice ? Math.round(dollarDelta / posPrice) : null;
              const rating = a.ticker ? ratingOf(a.ticker) : null;
              return (
                <li key={i} className="rounded border border-white/5 bg-bg-subtle p-3">
                  <div className="flex flex-wrap items-baseline gap-2">
                    <span className="text-xs text-text-muted">Portfolio action</span>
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
                      <span className="font-mono text-sm">
                        {dollarDelta >= 0 ? "+" : "−"}{fmtUsd(Math.abs(dollarDelta))}
                        {shareDelta != null && shareDelta !== 0 && (
                          <span className="ml-1 text-text-muted">
                            (~{Math.abs(shareDelta)} shares)
                          </span>
                        )}
                      </span>
                    )}
                    <span className="text-xs uppercase tracking-wide text-text-muted">{a.trigger.replace(/_/g, " ")}</span>
                  </div>
                  {rating && <p className="mt-1 text-xs text-text-muted">Stock rating: <span className="font-mono">{rating}</span></p>}
                  <p className="mt-2 text-sm text-text">{a.narrative}</p>
                  {a.magnitude_pct !== 0 && (
                    <p className="mt-1 text-xs text-text-muted">
                      target weight change: {a.magnitude_pct >= 0 ? "+" : ""}{a.magnitude_pct.toFixed(1)} pp
                      {posPrice && ` · current price $${posPrice.toFixed(2)}`}
                    </p>
                  )}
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
                  {persistedId && !DEMO_MODE && (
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
        <Help text={STOCK_RATING_HELP} />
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
                  <th className="px-3 py-2">Stock rating</th>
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

function fmtCap(v: number | null): string {
  if (v == null) return "—";
  if (v >= 1e12) return `$${(v / 1e12).toFixed(1)}T`;
  if (v >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (v >= 1e6) return `$${(v / 1e6).toFixed(0)}M`;
  return `$${v.toFixed(0)}`;
}

function Sparkline({ history }: { history: { date: string; close: number | null }[] }) {
  const pts = history.filter((h) => h.close != null) as { date: string; close: number }[];
  if (pts.length < 2) return <div className="h-12 text-xs text-text-muted">no history</div>;
  const closes = pts.map((p) => p.close);
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const range = max - min || 1;
  const W = 280;
  const H = 50;
  const stroke = pts[pts.length - 1].close >= pts[0].close ? "#22c55e" : "#ef4444";
  const path = pts
    .map((p, i) => {
      const x = (i / (pts.length - 1)) * W;
      const y = H - ((p.close - min) / range) * H;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={W} height={H} className="w-full">
      <path d={path} fill="none" stroke={stroke} strokeWidth={1.5} />
    </svg>
  );
}

function FactorBar({ label, z }: { label: string; z: number | null }) {
  if (z == null) {
    return (
      <div className="flex items-center gap-2 text-xs">
        <span className="w-20 uppercase text-text-muted">{label}</span>
        <span className="text-text-muted/50">— insufficient data</span>
      </div>
    );
  }
  const w = Math.min(Math.abs(z) / 3, 1) * 50;
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-20 uppercase text-text-muted">{label}</span>
      <div className="relative h-3 flex-1 overflow-hidden rounded bg-white/5">
        <div className="absolute inset-y-0 left-1/2 w-px bg-white/20" />
        <div
          className={`absolute inset-y-0 ${z >= 0 ? "bg-accent-green" : "bg-accent-red"}`}
          style={
            z >= 0
              ? { left: "50%", width: `${w}%` }
              : { right: "50%", width: `${w}%` }
          }
        />
      </div>
      <span className="w-10 text-right font-mono">{z >= 0 ? "+" : ""}{z.toFixed(2)}</span>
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
  const score = view.score || {};
  const info = view.info || {};
  const price = view.price || {};
  const position = view.position;
  const events = view.events || [];
  const news = view.news || [];
  const hasLLM = view.source === "cached" || view.source === "generated";

  return (
    <div className="mt-4 space-y-5 text-sm">
      {/* Lead — what this is */}
      <div>
        <p className="text-text">{view.lead}</p>
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-text-muted">
          {info.sector && <span>{info.sector}</span>}
          {info.industry && <span>· {info.industry}</span>}
          {info.market_cap_value && <span>· {fmtCap(info.market_cap_value)}</span>}
          {info.market_cap_bucket && <span>· {info.market_cap_bucket}-cap</span>}
        </div>
      </div>

      {/* Stance + price */}
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded border border-white/5 bg-bg-subtle p-3">
          <p className="text-xs uppercase text-text-muted">Stock rating</p>
          <p className="mt-1 font-mono text-base font-semibold">{score.recommendation ?? view.stance}</p>
          {score.composite_zscore != null && (
            <p className="mt-1 text-xs text-text-muted">
              composite z {score.composite_zscore >= 0 ? "+" : ""}{score.composite_zscore.toFixed(2)}σ
            </p>
          )}
        </div>
        <div className="rounded border border-white/5 bg-bg-subtle p-3">
          <p className="text-xs uppercase text-text-muted">Price</p>
          <p className="mt-1 font-mono text-base font-semibold">
            {price.latest_close != null ? `$${price.latest_close.toFixed(2)}` : "—"}
          </p>
          <div className="mt-1 flex gap-2 text-[10px] font-mono">
            {(["return_1m_pct", "return_3m_pct", "return_1y_pct"] as const).map((k, i) => {
              const label = ["1m", "3m", "1y"][i];
              const v = price[k];
              if (v == null) return <span key={k} className="text-text-muted/50">{label} —</span>;
              return (
                <span key={k} className={v >= 0 ? "text-accent-green" : "text-accent-red"}>
                  {label} {v >= 0 ? "+" : ""}{v.toFixed(1)}%
                </span>
              );
            })}
          </div>
        </div>
      </div>

      <Help text={STOCK_RATING_HELP} />

      {/* Sparkline 90d */}
      {price.history && price.history.length > 1 && (
        <div className="rounded border border-white/5 bg-bg-subtle p-3">
          <p className="text-xs uppercase text-text-muted">Last 90 days</p>
          <Sparkline history={price.history} />
        </div>
      )}

      {/* Your position */}
      {position && (
        <div className="rounded border border-accent-green/20 bg-accent-green/5 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-accent-green">
            You hold this
          </p>
          <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
            <div><span className="text-text-muted">Shares:</span> <span className="font-mono">{position.shares?.toFixed(position.shares < 10 ? 2 : 0)}</span></div>
            <div><span className="text-text-muted">Cost:</span> <span className="font-mono">{position.cost_basis != null ? `$${position.cost_basis.toFixed(2)}` : "—"}</span></div>
            <div><span className="text-text-muted">Value:</span> <span className="font-mono">{position.market_value != null ? `$${position.market_value.toLocaleString(undefined, { maximumFractionDigits: 0 })}` : "—"}</span></div>
            <div>
              <span className="text-text-muted">Unrealized:</span>{" "}
              {position.unrealized_pct != null ? (
                <span className={`font-mono ${position.unrealized_pct >= 0 ? "text-accent-green" : "text-accent-red"}`}>
                  {position.unrealized_pct >= 0 ? "+" : ""}{position.unrealized_pct.toFixed(1)}%
                </span>
              ) : "—"}
            </div>
          </div>
        </div>
      )}

      {/* Factor breakdown */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
          Factor breakdown
        </p>
        <p className="mt-1 text-xs text-text-muted">{view.factor_reasoning}</p>
        <div className="mt-3 space-y-1.5">
          <FactorBar label="Value" z={score.value} />
          <FactorBar label="Quality" z={score.quality} />
          <FactorBar label="Growth" z={score.growth} />
          <FactorBar label="Momentum" z={score.momentum} />
          <FactorBar label="Sentiment" z={score.sentiment} />
          <FactorBar label="Technical" z={score.technical} />
        </div>
      </div>

      {/* Recent events */}
      {events.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Recent events (90d)
          </p>
          <ul className="mt-2 space-y-1.5 text-xs">
            {events.slice(0, 5).map((e: any, i: number) => (
              <li key={i} className="rounded border border-white/5 bg-bg-subtle p-2">
                <div className="flex justify-between">
                  <span className="font-medium uppercase">{e.type}</span>
                  <span className="text-text-muted">
                    {e.occurred_at ? new Date(e.occurred_at).toLocaleDateString() : ""}
                  </span>
                </div>
                {e.source && <p className="text-text-muted">{e.source}</p>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Recent news */}
      {news.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Recent news (30d)
          </p>
          <ul className="mt-2 space-y-2 text-xs">
            {news.slice(0, 4).map((n: any, i: number) => (
              <li key={i}>
                <a href={n.url} target="_blank" rel="noreferrer" className="hover:underline">
                  {n.headline}
                </a>
                <p className="text-text-muted">
                  {n.source} · {n.published_at ? new Date(n.published_at).toLocaleDateString() : ""}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Deep thesis (LLM) */}
      <div className="border-t border-white/10 pt-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
          Deep thesis
        </p>
        {hasLLM ? (
          <div className="mt-2 space-y-2">
            {view.headline && <p className="font-medium">{view.headline}</p>}
            {view.bull_case && (
              <p>
                <span className="font-semibold text-accent-green">Bull:</span> {view.bull_case}
              </p>
            )}
            {view.bear_case && (
              <p>
                <span className="font-semibold text-accent-red">Bear:</span> {view.bear_case}
              </p>
            )}
            {view.narrative && <p className="text-text-muted">{view.narrative}</p>}
            {view.thesis_break_conditions && view.thesis_break_conditions.length > 0 && (
              <div>
                <p className="mt-2 text-xs font-semibold uppercase text-text-muted">
                  Break conditions
                </p>
                <ul className="ml-4 list-disc text-xs text-text-muted">
                  {view.thesis_break_conditions.map((c: string, i: number) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
            <ThesisDisclaimer />
          </div>
        ) : DEMO_MODE ? (
          <p className="mt-2 text-xs text-text-muted">
            No LLM thesis was generated for this ticker. The summary above is computed from factor data.
          </p>
        ) : (
          <div className="mt-2">
            <p className="text-xs text-text-muted">
              The summary above is deterministic from the factor data — every ticker has it.
              For a full LLM-written bull/bear narrative, kick off generation:
            </p>
            <button
              onClick={onGenerate}
              disabled={generating}
              className="mt-2 rounded border border-white/10 px-3 py-2 text-xs hover:bg-white/5 disabled:opacity-50"
            >
              {generating ? "Generating…" : "Generate deep thesis (single LLM call)"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
