"use client";

import { useState } from "react";

export function ConvictionEditor({
  ticker,
  initialOverride,
}: {
  ticker: string;
  initialOverride?: string | null;
}) {
  const [value, setValue] = useState(initialOverride || "");
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<string | null>(null);

  async function save() {
    setSaving(true);
    try {
      const res = await fetch(`/api/profile/overrides/${ticker}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thesis_override: value }),
      });
      setStatus(res.ok ? "saved" : "failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="rounded border border-white/10 bg-bg-card p-4">
      <h3 className="text-xs uppercase text-text-muted">Your overlay</h3>
      <textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Your thesis on this ticker, if different from the system's…"
        className="mt-2 h-24 w-full rounded border border-white/10 bg-bg-subtle p-2 text-sm"
      />
      <div className="mt-2 flex items-center gap-3">
        <button onClick={save} disabled={saving} className="rounded bg-accent-blue/80 px-3 py-1 text-xs text-bg">
          {saving ? "Saving…" : "Save overlay"}
        </button>
        {status && <span className="text-xs text-text-muted">{status}</span>}
      </div>
    </section>
  );
}
