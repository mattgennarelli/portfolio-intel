"use client";

import { useState } from "react";

const SCENARIOS = [
  { id: "ai_infra_minus_40", label: "AI infra −40%" },
  { id: "rates_plus_200bps", label: "Rates +200bps" },
  { id: "energy_supply_shock", label: "Energy supply shock" },
];

export function ScenarioRunner() {
  const [scenario, setScenario] = useState(SCENARIOS[0].id);
  const [result, setResult] = useState<any | null>(null);

  async function run() {
    const res = await fetch("/api/scenarios/stress-test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario }),
    });
    if (res.ok) setResult(await res.json());
  }

  return (
    <div>
      <div className="flex gap-3">
        <select
          value={scenario}
          onChange={(e) => setScenario(e.target.value)}
          className="rounded border border-white/10 bg-bg-card p-2 text-sm"
        >
          {SCENARIOS.map((s) => (
            <option key={s.id} value={s.id}>{s.label}</option>
          ))}
        </select>
        <button onClick={run} className="rounded bg-accent-blue/80 px-4 text-sm font-medium text-bg">Run</button>
      </div>
      {result && (
        <pre className="mt-4 overflow-x-auto rounded border border-white/10 bg-bg-card p-4 text-xs">
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </div>
  );
}
