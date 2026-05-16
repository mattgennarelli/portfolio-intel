import { AdvisorView } from "@/components/AdvisorView";
import { getAdvisorView } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function AdvisorPage() {
  const view = await getAdvisorView().catch((e) => ({ error: String(e) }) as any);

  if (view?.error) {
    return (
      <div>
        <h1 className="text-xl font-semibold">PM Advisor</h1>
        <p className="mt-2 text-sm text-accent-red">Failed to build advisor view: {view.error}</p>
        <p className="mt-1 text-sm text-text-muted">
          The advisor depends on factor scores + prices. If this is a fresh DB,
          run the nightly tier1 job once to populate scores.
        </p>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-xl font-semibold">PM Advisor</h1>
      <p className="mt-1 text-sm text-text-muted">
        Composition-first view: regime → model composition → diff → action chips.
        Existing Holdings + Universe tabs still work as the inspect tier.
      </p>
      <div className="mt-6">
        <AdvisorView initial={view} />
      </div>
    </div>
  );
}
