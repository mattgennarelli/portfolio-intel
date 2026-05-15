"use client";

import { useEffect, useState } from "react";
import { getLivePrices } from "@/lib/api";
import { HoldingsTable } from "./HoldingsTable";
import { PositionEditor } from "./PositionEditor";
import { CashEditor } from "./CashEditor";

type Snapshot = {
  account_id: string;
  portfolio_value: number;
  cash_balance: number;
  total_deposits: number;
  total_realized_gain: number;
  account_value: number;
  target_sum_pct: number;
  cash_headroom_pct: number;
  over_allocated_pct: number;
  positions: any[];
};

function fmtUsd(x: number, digits = 0) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(x);
}

function fmtSignedUsd(x: number, digits = 2) {
  const sign = x >= 0 ? "+" : "−";
  return `${sign}$${Math.abs(x).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

const POLL_MS = 30_000;

export function HoldingsView({ snapshot }: { snapshot: Snapshot }) {
  const [livePrices, setLivePrices] = useState<Record<string, number | null>>({});
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [cashOpen, setCashOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const fetchPrices = async () => {
      try {
        const r = await getLivePrices(snapshot.account_id);
        if (cancelled) return;
        setLivePrices(r.prices || {});
        setLastUpdated(new Date());
      } catch {
        /* ignore — keep last */
      }
    };
    fetchPrices();
    const id = setInterval(fetchPrices, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [snapshot.account_id]);

  let livePortfolioValue = 0;
  for (const p of snapshot.positions) {
    const shares = Number(p.shares);
    if (shares <= 0) continue;
    const price = livePrices[p.ticker] ?? p.price;
    if (price != null) livePortfolioValue += shares * price;
  }
  const accountValue = livePortfolioValue + snapshot.cash_balance;
  const deposits = snapshot.total_deposits;
  const totalReturnDollars = deposits > 0 ? accountValue - deposits : null;
  const totalReturnPct =
    totalReturnDollars != null && deposits > 0 ? (totalReturnDollars / deposits) * 100 : null;
  const returnColor =
    totalReturnDollars == null
      ? "text-text-muted"
      : totalReturnDollars > 0
        ? "text-accent-green"
        : totalReturnDollars < 0
          ? "text-accent-red"
          : "text-text";

  return (
    <>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="text-xs uppercase text-text-muted">Account value</div>
          <div className="mt-1 text-xl font-semibold font-mono">{fmtUsd(accountValue)}</div>
          {snapshot.cash_balance !== 0 && (
            <div className="mt-1 text-[11px] text-text-muted font-mono">
              cash {fmtUsd(snapshot.cash_balance, 2)}
            </div>
          )}
        </div>
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="text-xs uppercase text-text-muted">Deposits</div>
          <div className="mt-1 text-xl font-semibold font-mono">{fmtUsd(deposits)}</div>
        </div>
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="text-xs uppercase text-text-muted">Total return</div>
          <div className={`mt-1 text-xl font-semibold font-mono ${returnColor}`}>
            {totalReturnDollars == null
              ? "—"
              : `${fmtSignedUsd(totalReturnDollars)} (${totalReturnPct! >= 0 ? "+" : ""}${totalReturnPct!.toFixed(1)}%)`}
          </div>
        </div>
      </div>

      <div className="mt-6 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase text-text-muted">Positions</h2>
        <div className="flex gap-2">
          <button
            onClick={() => setCashOpen(true)}
            className="rounded border border-white/10 px-3 py-1 text-sm text-text-muted hover:bg-white/5 hover:text-text"
          >
            Deposit / Withdraw
          </button>
          <button
            onClick={() => setAddOpen(true)}
            className="rounded bg-accent-blue/80 px-3 py-1 text-sm text-white hover:bg-accent-blue"
          >
            + Add position
          </button>
        </div>
      </div>

      <div className="mt-2">
        <HoldingsTable snapshot={snapshot} livePrices={livePrices} lastUpdated={lastUpdated} />
      </div>

      {addOpen && (
        <PositionEditor
          accountId={snapshot.account_id}
          existing={null}
          livePrice={null}
          onClose={() => setAddOpen(false)}
        />
      )}
      {cashOpen && (
        <CashEditor accountId={snapshot.account_id} onClose={() => setCashOpen(false)} />
      )}
    </>
  );
}
