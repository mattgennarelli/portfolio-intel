"use client";

import Link from "next/link";
import { useState } from "react";
import type { ReactNode } from "react";
import { DemoBanner } from "@/components/DemoBanner";
import { DEMO_MODE } from "@/lib/demo-mode";

const PRIMARY = [
  { href: "/advisor", label: "Portfolio" },
  { href: "/transactions", label: "Transactions" },
  { href: "/profile", label: "Profile" },
];

const MORE = [
  { href: "/universe", label: "Universe" },
  { href: "/watchlist", label: "Watchlist" },
  { href: "/events", label: "Events" },
  { href: "/alerts", label: "Alerts" },
  { href: "/scenarios", label: "Scenarios" },
  { href: "/settings", label: "Settings" },
];

// The demo only links to pages that have something real to show.
const DEMO_NAV = [...PRIMARY, { href: "/universe", label: "Universe" }];

export default function AuthLayout({ children }: { children: ReactNode }) {
  const [moreOpen, setMoreOpen] = useState(false);
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="border-b border-white/10 bg-bg-subtle p-4 md:w-56 md:shrink-0 md:border-b-0 md:border-r">
        <Link href="/advisor" className="block text-sm font-semibold tracking-tight">
          Portfolio Intel
        </Link>
        <nav className="mt-2 flex flex-wrap gap-1 md:mt-6 md:block md:space-y-1">
          {(DEMO_MODE ? DEMO_NAV : PRIMARY).map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className="block rounded px-3 py-2 text-sm text-text-muted hover:bg-bg-card hover:text-text"
            >
              {n.label}
            </Link>
          ))}
          {DEMO_MODE ? null : (
            <>
              <button
                onClick={() => setMoreOpen((v) => !v)}
                className="block w-full rounded px-3 py-2 text-left text-sm text-text-muted hover:bg-bg-card hover:text-text"
              >
                More {moreOpen ? "▾" : "▸"}
              </button>
              {moreOpen && (
                <div className="ml-3 space-y-1 border-l border-white/10 pl-2">
                  {MORE.map((n) => (
                    <Link
                      key={n.href}
                      href={n.href}
                      className="block rounded px-3 py-1.5 text-xs text-text-muted hover:bg-bg-card hover:text-text"
                    >
                      {n.label}
                    </Link>
                  ))}
                </div>
              )}
            </>
          )}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8">
        <DemoBanner />
        {children}
      </main>
    </div>
  );
}
