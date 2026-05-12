export function EventTimeline({ events }: { events: any[] }) {
  if (!events?.length) {
    return <p className="text-sm text-text-muted">No events.</p>;
  }
  return (
    <ul className="space-y-2">
      {events.map((e) => (
        <li key={e.id} className="rounded border border-white/10 bg-bg-card p-3 text-sm">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="font-mono">{e.ticker}</span>
              <span className="text-xs text-text-muted">{e.event_type}</span>
            </div>
            <span className="text-xs text-text-muted">{new Date(e.occurred_at).toLocaleString()}</span>
          </div>
          {e.source_url ? (
            <a href={e.source_url} target="_blank" rel="noreferrer" className="mt-1 block text-xs text-accent-blue hover:underline">
              {e.source_url}
            </a>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
