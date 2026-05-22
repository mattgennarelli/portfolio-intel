"use client";

import { useEffect, useState } from "react";

import { getPicksFacets, getTopPicks } from "@/lib/api";

type Pick = {
  ticker: string;
  name: string | null;
  sector: string | null;
  industry: string | null;
  is_etf: boolean;
  market_cap_bucket: string | null;
  market_cap_value: number | null;
  composite_zscore: number | null;
  recommendation: string | null;
  factor_scores: {
    value: number | null;
    quality: number | null;
    growth: number | null;
    momentum: number | null;
    sentiment: number | null;
    technical: number | null;
  };
  latest_close: number | null;
  return_30d_pct: number | null;
};

type Facets = {
  sectors: string[];
  caps: string[];
  assets: string[];
  modes: [string, string][];
};

const MODE_LABELS: Record<string, string> = {
  composite: "Best overall",
  upside: "Upside",
  growth: "Growth",
  momentum: "Momentum",
  value: "Value",
  quality: "Quality",
};

function fmtCap(v: number | null): string {
  if (v == null) return "—";
  if (v >= 1e12) return `$${(v / 1e12).toFixed(1)}T`;
  if (v >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (v >= 1e6) return `$${(v / 1e6).toFixed(0)}M`;
  return `$${v.toFixed(0)}`;
}

function MiniFactor({ label, z }: { label: string; z: number | null }) {
  if (z == null) return (
    <span className="inline-block w-8 text-center font-mono text-[10px] text-text-muted/40">—</span>
  );
  const w = Math.min(Math.abs(z) / 3, 1) * 100;
  const pos = z >= 0;
  return (
    <div className="flex w-8 flex-col items-center" title={`${label} z=${z.toFixed(2)}`}>
      <div className="h-3 w-full overflow-hidden rounded-sm bg-white/5">
        <div
          className={`h-full ${pos ? "bg-accent-green" : "bg-accent-red"}`}
          style={{
            width: `${w}%`,
            marginLeft: pos ? "50%" : `${50 - w / 2}%`,
            transform: pos ? "translateX(-50%)" : `translateX(${(50 - w / 2) - 50}%)`,
          }}
        />
      </div>
      <span className="mt-0.5 text-[9px] uppercase text-text-muted">{label}</span>
    </div>
  );
}

export function TopPicks({ onTickerClick }: { onTickerClick?: (ticker: string) => void }) {
  const [facets, setFacets] = useState<Facets | null>(null);
  const [picks, setPicks] = useState<Pick[]>([]);
  const [loading, setLoading] = useState(true);
  const [asset, setAsset] = useState<"all" | "stock" | "etf">("all");
  const [cap, setCap] = useState<string>("all");
  const [sector, setSector] = useState<string>("all");
  const [mode, setMode] = useState<string>("composite");
  const [excludeHeld, setExcludeHeld] = useState(true);

  useEffect(() => {
    getPicksFacets().then(setFacets).catch(() => setFacets({ sectors: [], caps: [], assets: [], modes: [] }));
  }, []);

  useEffect(() => {
    setLoading(true);
    getTopPicks({ asset, cap, sector, mode, exclude_held: excludeHeld, limit: 15 })
      .then((d) => setPicks(d.picks || []))
      .catch(() => setPicks([]))
      .finally(() => setLoading(false));
  }, [asset, cap, sector, mode, excludeHeld]);

  return (
    <section className="rounded border border-white/10 bg-bg-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-text-muted">
          Today&apos;s top picks
        </h2>
        <label className="flex items-center gap-2 text-xs text-text-muted">
          <input
            type="checkbox"
            checked={excludeHeld}
            onChange={(e) => setExcludeHeld(e.target.checked)}
            className="h-3 w-3"
          />
          hide held
        </label>
      </div>

      {/* Filter chips */}
      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <ChipGroup
          label="asset"
          options={[["all", "All"], ["stock", "Stocks"], ["etf", "ETFs"]]}
          value={asset}
          onChange={(v) => setAsset(v as any)}
        />
        <ChipGroup
          label="cap"
          options={[["all", "All"], ["mega", "Mega"], ["large", "Large"], ["mid", "Mid"], ["small", "Small"]]}
          value={cap}
          onChange={setCap}
        />
        <div className="flex items-center gap-1">
          <span className="text-text-muted">sector:</span>
          <select
            value={sector}
            onChange={(e) => setSector(e.target.value)}
            className="rounded border border-white/10 bg-bg-subtle px-2 py-1 text-xs"
          >
            <option value="all">All sectors</option>
            {facets?.sectors.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-1">
          <span className="text-text-muted">rank by:</span>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="rounded border border-white/10 bg-bg-subtle px-2 py-1 text-xs"
          >
            {(facets?.modes || []).map(([key]) => (
              <option key={key} value={key}>{MODE_LABELS[key] ?? key}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Picks table */}
      <div className="mt-4 overflow-x-auto">
        {loading ? (
          <p className="py-6 text-center text-xs text-text-muted">loading…</p>
        ) : picks.length === 0 ? (
          <p className="py-6 text-center text-xs text-text-muted">No picks match those filters.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-xs uppercase tracking-wide text-text-muted">
              <tr className="border-b border-white/5">
                <th className="py-2 text-left font-medium">Ticker</th>
                <th className="py-2 text-left font-medium">Name</th>
                <th className="py-2 text-left font-medium">Sector</th>
                <th className="py-2 text-right font-medium">Cap</th>
                <th className="py-2 text-right font-medium">Price</th>
                <th className="py-2 text-right font-medium">30d</th>
                <th className="py-2 text-right font-medium">Z</th>
                <th className="py-2 text-center font-medium">V Q G M S T</th>
              </tr>
            </thead>
            <tbody>
              {picks.map((p) => (
                <tr
                  key={p.ticker}
                  className="border-b border-white/5 hover:bg-bg-subtle/50"
                >
                  <td className="py-2 font-mono">
                    <button
                      onClick={() => onTickerClick?.(p.ticker)}
                      className="font-semibold underline-offset-2 hover:underline"
                    >
                      {p.ticker}
                    </button>
                    {p.is_etf && (
                      <span className="ml-1 rounded bg-white/5 px-1 text-[9px] uppercase text-text-muted">
                        etf
                      </span>
                    )}
                  </td>
                  <td className="max-w-[18ch] truncate py-2 text-text-muted" title={p.name || ""}>
                    {p.name || "—"}
                  </td>
                  <td className="py-2 text-xs text-text-muted">{p.sector || "—"}</td>
                  <td className="py-2 text-right font-mono text-xs text-text-muted">
                    {fmtCap(p.market_cap_value)}
                  </td>
                  <td className="py-2 text-right font-mono">
                    {p.latest_close != null ? `$${p.latest_close.toFixed(2)}` : "—"}
                  </td>
                  <td className="py-2 text-right font-mono">
                    {p.return_30d_pct != null ? (
                      <span className={p.return_30d_pct >= 0 ? "text-accent-green" : "text-accent-red"}>
                        {p.return_30d_pct >= 0 ? "+" : ""}{p.return_30d_pct.toFixed(1)}%
                      </span>
                    ) : "—"}
                  </td>
                  <td className="py-2 text-right font-mono">
                    {p.composite_zscore != null ? (
                      <span className={p.composite_zscore >= 0 ? "text-accent-green" : "text-accent-red"}>
                        {p.composite_zscore >= 0 ? "+" : ""}{p.composite_zscore.toFixed(2)}
                      </span>
                    ) : "—"}
                  </td>
                  <td className="py-2">
                    <div className="flex justify-center gap-0.5">
                      <MiniFactor label="V" z={p.factor_scores.value} />
                      <MiniFactor label="Q" z={p.factor_scores.quality} />
                      <MiniFactor label="G" z={p.factor_scores.growth} />
                      <MiniFactor label="M" z={p.factor_scores.momentum} />
                      <MiniFactor label="S" z={p.factor_scores.sentiment} />
                      <MiniFactor label="T" z={p.factor_scores.technical} />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}

function ChipGroup({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: [string, string][];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="flex items-center gap-1">
      <span className="text-text-muted">{label}:</span>
      {options.map(([key, name]) => (
        <button
          key={key}
          onClick={() => onChange(key)}
          className={`rounded px-2 py-0.5 ${
            value === key
              ? "border border-accent-green/40 bg-accent-green/10 text-accent-green"
              : "border border-white/10 text-text-muted hover:bg-white/5"
          }`}
        >
          {name}
        </button>
      ))}
    </div>
  );
}
