"use client";

import { useState } from "react";
import { supabaseClient } from "@/lib/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<string | null>(null);

  async function sendMagicLink(e: React.FormEvent) {
    e.preventDefault();
    setStatus("sending...");
    const sb = supabaseClient();
    const { error } = await sb.auth.signInWithOtp({
      email,
      options: { shouldCreateUser: false, emailRedirectTo: `${window.location.origin}/auth/callback` },
    });
    // Same message either way for unknown addresses, so the form does not reveal who has access.
    const rejected = error && /signups not allowed/i.test(error.message);
    setStatus(error && !rejected ? error.message : "if that address has access, a magic link is on its way");
  }

  return (
    <main className="mx-auto max-w-md px-6 py-24">
      <h1 className="text-2xl font-semibold">Sign in</h1>
      <form onSubmit={sendMagicLink} className="mt-6 space-y-3">
        <input
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          className="w-full rounded border border-white/10 bg-bg-card p-3 text-sm"
        />
        <button className="w-full rounded bg-accent-blue/80 p-3 text-sm font-medium text-bg">
          Send magic link
        </button>
      </form>
      {status && <p className="mt-4 text-sm text-text-muted">{status}</p>}
    </main>
  );
}
