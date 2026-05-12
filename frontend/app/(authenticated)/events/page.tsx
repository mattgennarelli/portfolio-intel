import { EventTimeline } from "@/components/EventTimeline";
import { listEvents } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function EventsPage() {
  const events = await listEvents().catch(() => []);
  return (
    <div>
      <h1 className="text-xl font-semibold">Events</h1>
      <p className="mt-1 text-sm text-text-muted">
        Cross-portfolio event timeline. Clustered by ticker + day; one alert per cluster.
      </p>
      <div className="mt-6">
        <EventTimeline events={events} />
      </div>
    </div>
  );
}
