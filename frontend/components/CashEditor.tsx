"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { createTransaction } from "@/lib/api";

type Mode = "deposit" | "withdraw";

export function CashEditor({
  accountId,
  onClose,
}: {
  accountId: string;
  onClose: () => void;
}) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("deposit");
  const [amountInput, setAmountInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const amountNum = Number(amountInput);
  const amountValid = amountInput.trim() !== "" && !isNaN(amountNum) && amountNum > 0;

  const submit = async () => {
    if (!amountValid) return;
    setBusy(true);
    setErr(null);
    try {
      await createTransaction({
        account_id: accountId,
        type: mode,
        amount: amountNum,
      });
      router.refresh();
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "save failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded border border-white/10 bg-bg-card p-4 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Cash flow</h2>
          <button onClick={onClose} className="text-text-muted hover:text-text" aria-label="Close">
            ×
          </button>
        </div>

        <div className="mb-3 flex gap-1 text-xs">
          {(["deposit", "withdraw"] as Mode[]).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded px-2 py-1 ${
                mode === m ? "bg-white/10 text-text" : "text-text-muted hover:bg-white/5"
              }`}
            >
              {m === "deposit" ? "Deposit" : "Withdraw"}
            </button>
          ))}
        </div>

        <div className="mb-2">
          <label className="block text-xs text-text-muted">Amount</label>
          <input
            autoFocus
            type="number"
            step="0.01"
            min="0"
            value={amountInput}
            onChange={(e) => setAmountInput(e.target.value)}
            className="mt-1 w-full rounded bg-bg-subtle px-2 py-1 font-mono text-sm"
          />
        </div>

        {err && <div className="mt-2 text-xs text-accent-red">{err}</div>}

        <div className="mt-4 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded px-3 py-1 text-sm text-text-muted hover:bg-white/5"
          >
            Cancel
          </button>
          <button
            onClick={submit}
            disabled={!amountValid || busy}
            className="rounded bg-accent-blue/80 px-3 py-1 text-sm text-white hover:bg-accent-blue disabled:opacity-40"
          >
            {busy ? "Saving..." : "Save"}
          </button>
        </div>
      </div>
    </div>
  );
}
