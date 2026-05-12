import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto max-w-3xl px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">Portfolio Intel</h1>
      <p className="mt-4 text-text-muted">
        Autonomous monitoring, factor-grounded recommendations, citation-grounded LLM theses.
      </p>
      <div className="mt-8 grid gap-3">
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/holdings">
          → Holdings
        </Link>
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/watchlist">
          → Watchlist
        </Link>
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/universe">
          → Universe explorer
        </Link>
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/events">
          → Events
        </Link>
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/alerts">
          → Alerts
        </Link>
        <Link className="rounded border border-white/10 bg-bg-card p-4 hover:border-accent-blue/40" href="/profile">
          → Profile (conversational)
        </Link>
      </div>
    </main>
  );
}
