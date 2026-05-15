import { getPortfolioSnapshot, listTransactions } from "@/lib/api";
import { TransactionsTable } from "@/components/TransactionsTable";

export const dynamic = "force-dynamic";

export default async function TransactionsPage() {
  const snapshot = await getPortfolioSnapshot().catch(() => null);
  if (!snapshot) {
    return (
      <div>
        <h1 className="text-xl font-semibold">Transactions</h1>
        <p className="mt-2 text-sm text-text-muted">No account.</p>
      </div>
    );
  }
  const txs = await listTransactions(snapshot.account_id, 1000).catch(() => []);

  return (
    <div>
      <h1 className="text-xl font-semibold">Transactions</h1>
      <p className="mt-1 text-sm text-text-muted">
        Every deposit, withdraw, buy, and sell. Cash balance is{" "}
        <span className="font-mono text-text">
          {snapshot.cash_balance.toLocaleString("en-US", { style: "currency", currency: "USD" })}
        </span>{" "}
        · deposits{" "}
        <span className="font-mono text-text">
          {snapshot.total_deposits.toLocaleString("en-US", { style: "currency", currency: "USD" })}
        </span>
        .
      </p>
      <div className="mt-4">
        <TransactionsTable transactions={txs} />
      </div>
    </div>
  );
}
