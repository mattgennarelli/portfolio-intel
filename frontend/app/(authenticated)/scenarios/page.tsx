import { ScenarioRunner } from "@/components/ScenarioRunner";

export default function ScenariosPage() {
  return (
    <div>
      <h1 className="text-xl font-semibold">Scenarios</h1>
      <p className="mt-1 text-sm text-text-muted">
        Phase 2 — cross-holding correlation, named stress scenarios, factor exposure rollup.
      </p>
      <div className="mt-6">
        <ScenarioRunner />
      </div>
    </div>
  );
}
