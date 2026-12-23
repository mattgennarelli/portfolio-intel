import meta from "@/demo-data/meta.json";
import { DEMO_MODE } from "@/lib/demo-mode";

export function DemoBanner() {
  if (!DEMO_MODE) return null;
  return (
    <p className="mb-4 inline-block rounded border border-accent-amber/40 bg-accent-amber/10 px-3 py-1 text-xs text-accent-amber">
      Demo: fictional portfolio, data as of {meta.as_of}
    </p>
  );
}
