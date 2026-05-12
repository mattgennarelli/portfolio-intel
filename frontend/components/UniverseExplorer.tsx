"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

export function UniverseExplorer({
  items,
  sector,
  search,
}: {
  items: any[];
  sector?: string;
  search?: string;
}) {
  const router = useRouter();
  const [q, setQ] = useState(search || "");

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const params = new URLSearchParams();
    if (q) params.set("search", q);
    if (sector) params.set("sector", sector);
    router.push(`/universe?${params.toString()}`);
  }

  return (
    <div>
      <form onSubmit={submit} className="flex gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="search ticker or company name…"
          className="flex-1 rounded border border-white/10 bg-bg-card p-2 text-sm"
        />
        <button className="rounded bg-accent-blue/80 px-4 text-sm font-medium text-bg">Search</button>
      </form>
      <div className="mt-4 overflow-x-auto rounded border border-white/10">
        <table className="w-full text-sm">
          <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
            <tr>
              <th className="px-3 py-2">Ticker</th>
              <th className="px-3 py-2">Name</th>
              <th className="px-3 py-2">Sector</th>
              <th className="px-3 py-2">Cap</th>
            </tr>
          </thead>
          <tbody>
            {items.map((t) => (
              <tr key={t.ticker} className="border-t border-white/5">
                <td className="px-3 py-2 font-mono">
                  <Link href={`/universe/${t.ticker}`} className="hover:text-accent-blue">
                    {t.ticker}
                  </Link>
                </td>
                <td className="px-3 py-2 text-text-muted">{t.name || "—"}</td>
                <td className="px-3 py-2 text-text-muted">{t.sector || "—"}</td>
                <td className="px-3 py-2 text-text-muted">{t.market_cap_bucket || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
