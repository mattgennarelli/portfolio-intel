import Link from "next/link";
import type { ReactNode } from "react";

const NAV = [
  { href: "/advisor", label: "PM Advisor" },
  { href: "/holdings", label: "Holdings" },
  { href: "/transactions", label: "Transactions" },
  { href: "/watchlist", label: "Watchlist" },
  { href: "/universe", label: "Universe" },
  { href: "/events", label: "Events" },
  { href: "/alerts", label: "Alerts" },
  { href: "/profile", label: "Profile" },
  { href: "/scenarios", label: "Scenarios" },
  { href: "/settings", label: "Settings" },
];

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 border-r border-white/10 bg-bg-subtle p-4">
        <Link href="/" className="block text-sm font-semibold tracking-tight">
          Portfolio Intel
        </Link>
        <nav className="mt-6 space-y-1">
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className="block rounded px-3 py-2 text-sm text-text-muted hover:bg-bg-card hover:text-text"
            >
              {n.label}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-8">{children}</main>
    </div>
  );
}
