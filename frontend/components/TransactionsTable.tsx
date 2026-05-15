type Transaction = {
  id: string;
  type: "deposit" | "withdraw" | "buy" | "sell";
  ticker: string | null;
  shares: number | null;
  price: number | null;
  amount: number;
  realized_gain: number | null;
  occurred_at: string;
  notes: string | null;
};

function fmtUsd(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(x);
}

function fmtSignedUsd(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  const sign = x >= 0 ? "+" : "−";
  return `${sign}$${Math.abs(x).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

function fmtDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}

const TYPE_STYLE: Record<Transaction["type"], string> = {
  deposit: "text-accent-green",
  withdraw: "text-accent-red",
  buy: "text-accent-blue",
  sell: "text-accent-amber",
};

export function TransactionsTable({ transactions }: { transactions: Transaction[] }) {
  if (!transactions.length) {
    return <p className="text-sm text-text-muted">No transactions.</p>;
  }
  return (
    <div className="overflow-x-auto rounded border border-white/10">
      <table className="w-full text-sm">
        <thead className="bg-bg-subtle text-left text-xs uppercase text-text-muted">
          <tr>
            <th className="px-3 py-2">Date</th>
            <th className="px-3 py-2">Type</th>
            <th className="px-3 py-2">Ticker</th>
            <th className="px-3 py-2 text-right">Shares</th>
            <th className="px-3 py-2 text-right">Price</th>
            <th className="px-3 py-2 text-right">Amount</th>
            <th className="px-3 py-2 text-right">Realized</th>
            <th className="px-3 py-2">Notes</th>
          </tr>
        </thead>
        <tbody>
          {transactions.map((t) => {
            const amountColor =
              t.amount > 0 ? "text-accent-green" : t.amount < 0 ? "text-accent-red" : "text-text";
            const realizedColor =
              t.realized_gain == null
                ? "text-text-muted"
                : t.realized_gain > 0
                  ? "text-accent-green"
                  : t.realized_gain < 0
                    ? "text-accent-red"
                    : "text-text";
            return (
              <tr key={t.id} className="border-t border-white/5 hover:bg-bg-card/50">
                <td className="px-3 py-2 font-mono text-text-muted">{fmtDate(t.occurred_at)}</td>
                <td className={`px-3 py-2 text-xs uppercase ${TYPE_STYLE[t.type]}`}>{t.type}</td>
                <td className="px-3 py-2 font-mono">{t.ticker ?? "—"}</td>
                <td className="px-3 py-2 text-right font-mono">
                  {t.shares == null ? "—" : t.shares.toLocaleString()}
                </td>
                <td className="px-3 py-2 text-right font-mono">{fmtUsd(t.price)}</td>
                <td className={`px-3 py-2 text-right font-mono ${amountColor}`}>
                  {fmtSignedUsd(t.amount)}
                </td>
                <td className={`px-3 py-2 text-right font-mono ${realizedColor}`}>
                  {t.realized_gain == null ? "—" : fmtSignedUsd(t.realized_gain)}
                </td>
                <td className="px-3 py-2 text-xs text-text-muted">{t.notes ?? ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
