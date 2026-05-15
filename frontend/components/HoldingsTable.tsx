"use client";

import { useState } from "react";
import Link from "next/link";
import { bucketForZscore } from "@/lib/recommend";
import { RecommendationBadge } from "./RecommendationBadge";
import { PositionEditor } from "./PositionEditor";

type SnapshotPosition = {
  id: string;
  ticker: string;
  shares: number;
  price: number | null;
  market_value: number | null;
  target_weight_pct: number | null;
  current_weight_pct: number | null;
  drift_pp: number | null;
  target_dollars: number | null;
  dollar_delta: number | null;
  share_delta: number | null;
  recommendation: string | null;
  composite_zscore: number | null;
  theme_weights: Record<string, number> | null;
  cost_basis: number | null;
  is_etf: boolean;
};

type Snapshot = {
  account_id: string;
  portfolio_value: number;
  target_sum_pct: number;
  cash_headroom_pct: number;
  over_allocated_pct: number;
  positions: SnapshotPosition[];
};

function fmtPct(x: number | null | undefined, digits = 1) {
  return x == null ? "—" : `${x.toFixed(digits)}%`;
}

function fmtUsd(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(x);
}

function fmtSignedDollars(x: number | null | undefined, digits = 0) {
  if (x == null) return "—";
  const sign = x >= 0 ? "+" : "−";
  return `${sign}$${Math.abs(x).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

type LiveDerived = {
  price: number | null;
  marketValue: number | null;
  currentWeightPct: number | null;
  driftPp: number | null;
  dollarDelta: number | null;
  shareDelta: number | null;
  bucket: string | null;
};

function deriveLive(
  positions: SnapshotPosition[],
  livePrices: Record<string, number | null>,
): { perTicker: Record<string, LiveDerived>; portfolioValue: number } {
  const priced = positions.map((p) => {
    const price = livePrices[p.ticker] ?? p.price;
    const marketValue = price != null ? p.shares * price : null;
    return { p, price, marketValue };
  });
  const portfolioValue = priced.reduce(
    (acc, r) => acc + (r.marketValue ?? 0),
    0,
  );
  const out: Record<string, LiveDerived> = {};
  for (const { p, price, marketValue } of priced) {
    const currentWeightPct =
      portfolioValue > 0 && marketValue != null ? (marketValue / portfolioValue) * 100 : null;
    const driftPp =
      p.target_weight_pct != null && currentWeightPct != null
        ? currentWeightPct - p.target_weight_pct
        : null;
    const targetDollars =
      p.target_weight_pct != null && portfolioValue > 0
        ? (p.target_weight_pct / 100) * portfolioValue
        : null;
    const dollarDelta =
      targetDollars != null && marketValue != null ? targetDollars - marketValue : null;
    const shareDelta = dollarDelta != null && price ? dollarDelta / price : null;
    const bucket = bucketForZscore(p.composite_zscore, { held: true, driftPp });
    out[p.ticker] = { price, marketValue, currentWeightPct, driftPp, dollarDelta, shareDelta, bucket };
  }
  return { perTicker: out, portfolioValue };
}

function returnFigures(
  price: number | null,
  cost: number | null,
  shares: number,
): { dollars: number; pct: number } | null {
  if (price == null || cost == null || cost <= 0) return null;
  return { dollars: (price - cost) * shares, pct: ((price - cost) / cost) * 100 };
}

export function HoldingsTable({
  snapshot,
  livePrices,
  lastUpdated,
}: {
  snapshot: Snapshot;
  livePrices: Record<string, number | null>;
  lastUpdated: Date | null;
}) {
  const [editTarget, setEditTarget] = useState<SnapshotPosition | null>(null);
  const positions = snapshot.positions.filter((p) => Number(p.shares) > 0);

  if (!positions.length) {
    return <p className="text-sm text-text-muted">No positions.</p>;
  }

  const { perTicker } = deriveLive(positions, livePrices);

  return (
    <div>
      <div className="mb-2 flex items-center justify-end text-xs text-text-muted">
        <span className="font-mono">
          {lastUpdated ? `live · ${lastUpdated.toLocaleTimeString()}` : "loading prices..."}
        </span>
      </div>
      <div className="overflow-x-auto rounded border border-white/10">
        <table className="w-full text-sm">
          <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
            <tr>
              <th className="px-3 py-2">Ticker</th>
              <th className="px-3 py-2 text-right">Shares</th>
              <th className="px-3 py-2 text-right">Buy price</th>
              <th className="px-3 py-2 text-right">Current price</th>
              <th className="px-3 py-2 text-right">Market value</th>
              <th className="px-3 py-2 text-right">Return</th>
              <th className="px-3 py-2 text-right">Target weight</th>
              <th className="px-3 py-2 text-right">Current weight</th>
              <th className="px-3 py-2">Recommendation</th>
              <th className="px-3 py-2 text-right"></th>
            </tr>
          </thead>
          <tbody>
            {positions.map((p) => {
              const d = perTicker[p.ticker];
              const ret = returnFigures(d?.price ?? null, p.cost_basis, p.shares);
              const retColor =
                ret == null
                  ? "text-text-muted"
                  : ret.dollars > 0
                    ? "text-accent-green"
                    : ret.dollars < 0
                      ? "text-accent-red"
                      : "text-text";
              return (
                <tr key={p.id} className="border-t border-white/5 hover:bg-bg-card/50">
                  <td className="px-3 py-2 font-mono">
                    <Link href={`/universe/${p.ticker}`} className="hover:text-accent-blue">
                      {p.ticker}
                    </Link>
                    {p.is_etf && (
                      <span className="ml-1 rounded bg-white/5 px-1 text-[10px] uppercase text-text-muted">
                        etf
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right font-mono">{p.shares.toLocaleString()}</td>
                  <td className="px-3 py-2 text-right font-mono text-text-muted">
                    {fmtUsd(p.cost_basis)}
                  </td>
                  <td className="px-3 py-2 text-right font-mono">{fmtUsd(d?.price ?? null)}</td>
                  <td className="px-3 py-2 text-right font-mono">{fmtUsd(d?.marketValue ?? null)}</td>
                  <td className={`px-3 py-2 text-right font-mono ${retColor}`}>
                    {ret == null
                      ? "—"
                      : `${fmtSignedDollars(ret.dollars, 2)} (${ret.pct >= 0 ? "+" : ""}${ret.pct.toFixed(1)}%)`}
                  </td>
                  <td className="px-3 py-2 text-right font-mono">{fmtPct(p.target_weight_pct)}</td>
                  <td className="px-3 py-2 text-right font-mono">{fmtPct(d?.currentWeightPct ?? null)}</td>
                  <td className="px-3 py-2">
                    {d?.bucket ? (
                      <RecommendationBadge value={d.bucket} shareDelta={d.shareDelta} />
                    ) : (
                      <span className="text-text-muted">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      onClick={() => setEditTarget(p)}
                      className="rounded border border-white/10 px-2 py-0.5 text-xs text-text-muted hover:bg-white/5 hover:text-text"
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {editTarget && (
        <PositionEditor
          accountId={snapshot.account_id}
          existing={{
            ticker: editTarget.ticker,
            shares: editTarget.shares,
            cost_basis: editTarget.cost_basis,
          }}
          livePrice={livePrices[editTarget.ticker] ?? editTarget.price ?? null}
          onClose={() => setEditTarget(null)}
        />
      )}
    </div>
  );
}
