"use client";

import { useState } from "react";

import { patchProfile } from "@/lib/api";
import { DEMO_MODE } from "@/lib/demo-mode";

type ProfileSnapshot = {
  risk_tolerance?: number | null;
  time_horizon?: string | null;
  cash_floor_pct?: number | string | null;
  broad_anchor_pct?: number | string | null;
  defensive_floor_pct?: number | string | null;
  max_single_position_pct?: number | string | null;
  max_sector_pct?: number | string | null;
  themes?: Record<string, number> | null;
  constraints?: string[] | null;
};

function n(v: unknown, fallback = 0): number {
  if (v === null || v === undefined || v === "") return fallback;
  const x = Number(v);
  return Number.isFinite(x) ? x : fallback;
}

export function IPSForm({ initial }: { initial: ProfileSnapshot }) {
  const [rt, setRt] = useState(n(initial.risk_tolerance, 5));
  const [horizon, setHorizon] = useState((initial.time_horizon || "medium") as "short" | "medium" | "long");
  const [cashFloor, setCashFloor] = useState(n(initial.cash_floor_pct, 0));
  const [broadAnchor, setBroadAnchor] = useState(n(initial.broad_anchor_pct, 0));
  const [defensiveFloor, setDefensiveFloor] = useState(n(initial.defensive_floor_pct, 0));
  const [maxSingle, setMaxSingle] = useState(n(initial.max_single_position_pct, 25));
  const [maxSector, setMaxSector] = useState(n(initial.max_sector_pct, 40));
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const floorTotal = cashFloor + broadAnchor + defensiveFloor;
  const residual = Math.max(0, 100 - floorTotal);
  const coreShare = Math.max(0.30, 0.70 - 0.05 * rt);
  const upsideShare = Math.min(0.55, 0.05 + 0.05 * rt);
  const sectorShare = Math.max(0, 1 - coreShare - upsideShare);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await patchProfile({
        risk_tolerance: rt,
        time_horizon: horizon,
        cash_floor_pct: cashFloor,
        broad_anchor_pct: broadAnchor,
        defensive_floor_pct: defensiveFloor,
        max_single_position_pct: maxSingle,
        max_sector_pct: maxSector,
        reason: "IPS form update",
      });
      setSavedAt(new Date().toLocaleTimeString());
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  const floorWarn = floorTotal > 100;

  return (
    <div className="rounded border border-white/10 bg-bg-card p-6">
      <h2 className="text-base font-semibold">Investment Policy Statement</h2>
      <p className="mt-1 text-sm text-text-muted">
        Your stated portfolio policy. The PM advisor uses these as hard floors + caps; the residual is allocated by RT.
      </p>

      <fieldset disabled={DEMO_MODE} className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-2">
        {/* Risk tolerance */}
        <div>
          <label className="block text-xs font-medium uppercase tracking-wide text-text-muted">
            Risk tolerance ({rt}/10)
          </label>
          <input
            type="range"
            min={1}
            max={10}
            value={rt}
            onChange={(e) => setRt(Number(e.target.value))}
            className="mt-2 w-full"
          />
          <p className="mt-1 text-xs text-text-muted">
            Drives the residual split: core {(coreShare * 100).toFixed(0)}% / upside {(upsideShare * 100).toFixed(0)}% / sector {(sectorShare * 100).toFixed(0)}%
          </p>
        </div>

        {/* Time horizon */}
        <div>
          <label className="block text-xs font-medium uppercase tracking-wide text-text-muted">Time horizon</label>
          <select
            value={horizon}
            onChange={(e) => setHorizon(e.target.value as "short" | "medium" | "long")}
            className="mt-2 w-full rounded border border-white/10 bg-bg-subtle px-3 py-2 text-sm"
          >
            <option value="short">Short (&lt;2y)</option>
            <option value="medium">Medium (2–7y)</option>
            <option value="long">Long (&gt;7y)</option>
          </select>
          <p className="mt-1 text-xs text-text-muted">Informational — does not shift composition weights.</p>
        </div>

        {/* Floors */}
        <NumField
          label="Cash floor %"
          value={cashFloor}
          set={setCashFloor}
          hint="Minimum cash position. Never recommended below."
        />
        <NumField
          label="Broad-market anchor %"
          value={broadAnchor}
          set={setBroadAnchor}
          hint="Required floor in VTI/VOO/etc. If 0, model can recommend selling broad ETFs."
        />
        <NumField
          label="Defensive floor %"
          value={defensiveFloor}
          set={setDefensiveFloor}
          hint="Required low-vol/dividend ETFs (XLU, XLP, VYM, …)."
        />

        {/* Caps */}
        <NumField
          label="Max single position %"
          value={maxSingle}
          set={setMaxSingle}
          hint="Per-ticker cap. Excess spills to broad anchor (or cash)."
        />
        <NumField
          label="Max sector %"
          value={maxSector}
          set={setMaxSector}
          hint="Cap on any one GICS sector across the whole composition."
        />
      </fieldset>

      {/* Summary strip */}
      <div className="mt-6 rounded border border-white/5 bg-bg-subtle p-3 text-xs text-text-muted">
        <p>
          <strong className="text-text">Floors:</strong> cash {cashFloor.toFixed(1)}% + broad {broadAnchor.toFixed(1)}% + defensive {defensiveFloor.toFixed(1)}% = {floorTotal.toFixed(1)}%
        </p>
        <p>
          <strong className="text-text">Residual:</strong> {residual.toFixed(1)}% → core {(residual * coreShare).toFixed(1)}% / upside {(residual * upsideShare).toFixed(1)}% / sector {(residual * sectorShare).toFixed(1)}%
        </p>
        {floorWarn && (
          <p className="mt-2 text-accent-red">
            Floors sum to {floorTotal.toFixed(1)}% &gt; 100%. The advisor will scale them down proportionally.
          </p>
        )}
      </div>

      <div className={DEMO_MODE ? "hidden" : "mt-6 flex items-center gap-3"}>
        <button
          onClick={save}
          disabled={saving}
          className="rounded border border-accent-green/40 bg-accent-green/10 px-4 py-2 text-sm font-medium text-accent-green hover:bg-accent-green/20 disabled:opacity-50"
        >
          {saving ? "Saving…" : "Save IPS"}
        </button>
        {savedAt && <span className="text-xs text-text-muted">Saved at {savedAt}</span>}
        {error && <span className="text-xs text-accent-red">Error: {error}</span>}
      </div>
    </div>
  );
}

function NumField({
  label,
  value,
  set,
  hint,
}: {
  label: string;
  value: number;
  set: (v: number) => void;
  hint?: string;
}) {
  return (
    <div>
      <label className="block text-xs font-medium uppercase tracking-wide text-text-muted">{label}</label>
      <input
        type="number"
        min={0}
        max={100}
        step="0.5"
        value={value}
        onChange={(e) => set(n(e.target.value, 0))}
        className="mt-2 w-full rounded border border-white/10 bg-bg-subtle px-3 py-2 font-mono text-sm"
      />
      {hint && <p className="mt-1 text-xs text-text-muted">{hint}</p>}
    </div>
  );
}
