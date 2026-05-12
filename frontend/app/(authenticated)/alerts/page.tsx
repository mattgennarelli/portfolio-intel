import { AlertHistoryList } from "@/components/AlertHistoryList";
import { listAlerts } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function AlertsPage() {
  const alerts = await listAlerts().catch(() => []);
  return (
    <div>
      <h1 className="text-xl font-semibold">Alerts</h1>
      <p className="mt-1 text-sm text-text-muted">
        Single-alert-per-ticker-per-day. Recommendation changes always alert.
      </p>
      <div className="mt-6">
        <AlertHistoryList alerts={alerts} />
      </div>
    </div>
  );
}
