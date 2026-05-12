export function AlertHistoryList({ alerts }: { alerts: any[] }) {
  if (!alerts?.length) {
    return <p className="text-sm text-text-muted">No alerts in the last 30 days.</p>;
  }
  return (
    <ul className="space-y-2">
      {alerts.map((a) => (
        <li key={a.id} className="rounded border border-white/10 bg-bg-card p-3">
          <div className="flex items-center justify-between text-xs text-text-muted">
            <span>{a.alert_date} · {a.severity.toUpperCase()} · {a.channel}</span>
            <span>{a.delivered ? "delivered" : "pending"}</span>
          </div>
          <pre className="mt-2 whitespace-pre-wrap text-sm">{a.message}</pre>
        </li>
      ))}
    </ul>
  );
}
