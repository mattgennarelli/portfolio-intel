"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { upsertHolding, createTransaction } from "@/lib/api";

type Mode = "buy" | "sell" | "cost" | "new";

type ExistingPosition = {
  ticker: string;
  shares: number;
  cost_basis: number | null;
};

export function PositionEditor({
  accountId,
  existing,
  livePrice,
  onClose,
}: {
  accountId: string;
  existing: ExistingPosition | null;
  livePrice: number | null;
  onClose: () => void;
}) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>(existing ? "buy" : "new");
  const [ticker, setTicker] = useState("");
  const [sharesInput, setSharesInput] = useState("");
  const [priceInput, setPriceInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const sharesNum = Number(sharesInput);
  const priceNum = Number(priceInput);
  const sharesValid = sharesInput.trim() !== "" && !isNaN(sharesNum) && sharesNum > 0;
  const priceValid = priceInput.trim() !== "" && !isNaN(priceNum) && priceNum >= 0;

  let preview: {
    newShares: number;
    newAvg: number | null;
    realizedDollars?: number;
    realizedPct?: number;
  } | null = null;
  if (existing) {
    const curShares = existing.shares;
    const curAvg = existing.cost_basis;
    if (mode === "buy" && sharesValid && priceValid) {
      const newShares = curShares + sharesNum;
      const oldCostTotal = curAvg != null ? curAvg * curShares : priceNum * curShares;
      const newAvg = (oldCostTotal + priceNum * sharesNum) / newShares;
      preview = { newShares, newAvg };
    } else if (mode === "sell" && sharesValid && sharesNum <= curShares) {
      preview = { newShares: curShares - sharesNum, newAvg: curAvg };
      if (priceValid && curAvg != null && curAvg > 0) {
        preview.realizedDollars = (priceNum - curAvg) * sharesNum;
        preview.realizedPct = ((priceNum - curAvg) / curAvg) * 100;
      }
    } else if (mode === "cost" && priceValid) {
      preview = { newShares: curShares, newAvg: priceNum };
    }
  }

  const canSubmit = (() => {
    if (mode === "new") return ticker.trim() !== "" && sharesValid && priceValid;
    if (mode === "buy") return sharesValid && priceValid;
    if (mode === "sell")
      return sharesValid && priceValid && existing != null && sharesNum <= existing.shares;
    if (mode === "cost") return priceValid;
    return false;
  })();

  const submit = async () => {
    if (!canSubmit) return;
    setBusy(true);
    setErr(null);
    try {
      if (mode === "new") {
        await createTransaction({
          account_id: accountId,
          type: "buy",
          ticker: ticker.trim().toUpperCase(),
          shares: sharesNum,
          price: priceNum,
        });
      } else if (mode === "buy" && existing) {
        await createTransaction({
          account_id: accountId,
          type: "buy",
          ticker: existing.ticker,
          shares: sharesNum,
          price: priceNum,
        });
      } else if (mode === "sell" && existing) {
        await createTransaction({
          account_id: accountId,
          type: "sell",
          ticker: existing.ticker,
          shares: sharesNum,
          price: priceNum,
        });
      } else if (mode === "cost" && existing && preview) {
        await upsertHolding({
          account_id: accountId,
          ticker: existing.ticker,
          shares: preview.newShares,
          cost_basis: preview.newAvg ?? undefined,
        });
      }
      router.refresh();
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "save failed");
    } finally {
      setBusy(false);
    }
  };

  const title = existing ? `Edit ${existing.ticker}` : "Add position";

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
          <h2 className="text-sm font-semibold">{title}</h2>
          <button onClick={onClose} className="text-text-muted hover:text-text" aria-label="Close">
            ×
          </button>
        </div>

        {existing && (
          <div className="mb-3 flex gap-1 text-xs">
            {(["buy", "sell", "cost"] as Mode[]).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`rounded px-2 py-1 ${
                  mode === m ? "bg-white/10 text-text" : "text-text-muted hover:bg-white/5"
                }`}
              >
                {m === "buy" ? "Buy more" : m === "sell" ? "Sell" : "Set cost"}
              </button>
            ))}
          </div>
        )}

        {existing && (
          <div className="mb-3 text-xs text-text-muted">
            Current: {existing.shares} shares
            {existing.cost_basis != null ? ` @ $${existing.cost_basis.toFixed(2)} avg` : ""}
          </div>
        )}

        {mode === "new" && (
          <div className="mb-2">
            <label className="block text-xs text-text-muted">Ticker</label>
            <input
              autoFocus
              value={ticker}
              onChange={(e) => setTicker(e.target.value.toUpperCase())}
              className="mt-1 w-full rounded bg-bg-subtle px-2 py-1 font-mono text-sm"
            />
          </div>
        )}

        {(mode === "buy" || mode === "sell" || mode === "new") && (
          <div className="mb-2">
            <label className="block text-xs text-text-muted">
              {mode === "sell" ? "Shares to sell" : "Shares"}
            </label>
            <input
              autoFocus={mode !== "new"}
              type="number"
              step="0.0001"
              min="0"
              value={sharesInput}
              onChange={(e) => setSharesInput(e.target.value)}
              className="mt-1 w-full rounded bg-bg-subtle px-2 py-1 font-mono text-sm"
            />
          </div>
        )}

        {(mode === "buy" || mode === "cost" || mode === "new" || mode === "sell") && (
          <div className="mb-2">
            <label className="block text-xs text-text-muted">
              {mode === "cost"
                ? "Avg cost / share"
                : mode === "sell"
                  ? "Sell price / share"
                  : "Fill price / share"}
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              value={priceInput}
              onChange={(e) => setPriceInput(e.target.value)}
              placeholder={livePrice != null ? `live ${livePrice.toFixed(2)}` : undefined}
              className="mt-1 w-full rounded bg-bg-subtle px-2 py-1 font-mono text-sm"
            />
          </div>
        )}

        {preview && (
          <div className="mt-3 space-y-1 rounded bg-bg-subtle px-2 py-1 text-xs text-text-muted">
            <div>
              After: {preview.newShares} shares
              {preview.newAvg != null ? ` @ $${preview.newAvg.toFixed(2)} avg` : ""}
            </div>
            {preview.realizedDollars != null && preview.realizedPct != null && (
              <div
                className={
                  preview.realizedDollars > 0
                    ? "text-accent-green"
                    : preview.realizedDollars < 0
                      ? "text-accent-red"
                      : ""
                }
              >
                Realized:{" "}
                {`${preview.realizedDollars >= 0 ? "+" : "−"}$${Math.abs(preview.realizedDollars).toLocaleString(
                  "en-US",
                  { minimumFractionDigits: 2, maximumFractionDigits: 2 },
                )} (${preview.realizedPct >= 0 ? "+" : ""}${preview.realizedPct.toFixed(1)}%)`}
              </div>
            )}
          </div>
        )}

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
            disabled={!canSubmit || busy}
            className="rounded bg-accent-blue/80 px-3 py-1 text-sm text-white hover:bg-accent-blue disabled:opacity-40"
          >
            {busy ? "Saving..." : "Save"}
          </button>
        </div>
      </div>
    </div>
  );
}
