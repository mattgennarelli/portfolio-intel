"use client";

import Link from "next/link";
import { useState } from "react";
import type { ReactNode } from "react";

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

export default function AuthLayout({ children }: { children: ReactNode }) {
  const [moreOpen, setMoreOpen] = useState(false);
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 border-r border-white/10 bg-bg-subtle p-4">
        <Link href="/advisor" className="block text-sm font-semibold tracking-tight">
          Portfolio Intel
        </Link>
        <nav className="mt-6 space-y-1">
          {PRIMARY.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className="block rounded px-3 py-2 text-sm text-text-muted hover:bg-bg-card hover:text-text"
            >
              {n.label}
            </Link>
          ))}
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
        </nav>
      </aside>
      <main className="flex-1 p-8">{children}</main>
    </div>
  );
}
