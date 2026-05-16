# Overnight progress log — 2026-05-15 → 2026-05-16

Working through the PM Advisor redesign per `docs/pm-advisor-redesign.md`.
Each section logs: timestamp · what · result · commit hash if applicable.

## Guardrails respected
- No bulk LLM ops (lazy-only)
- No destructive changes (additive migrations only)
- No remote push
- No .env or secret modifications
- Servers on :3000 and :8000 stay up
- Tests stay green as a gate between layers
- Commit after each layer

## Cost budget
- Soft target: <$5 for the night
- Hard ceiling: $10 (well under the $20/day limit)

## Progress

### 2026-05-15 23:28 EDT — Session start
Baseline tests: 55 passed, 1 skipped (eval fixture), 1 deprecation warning. Ready to begin.

### 2026-05-15 23:30 EDT — Layer 1: Audit
**Reusable code (data plane + factor engine — keep as-is):**
- `factors/` (V/Q/G/M/S/T + ETF cohort) — z-scores feed slot-filling layer
- `theses/` schema + generator — extend for "what this is" lead + universe-wide lazy
- `db/` schema — add additive migrations for `composition_snapshots`, `action_state`, `regime_snapshots`
- `api/routes/portfolio.py` candidates endpoint — keep; add categorized variant
- `alerts/`, `events/`, `anomaly/` — feed action triggers
- `portfolio/snapshot.py` — keep (becomes inspect-tier data source)
- `db/repositories/factor_scores.top_buy_candidates` — extend for category slicing

**Replaced / reframed:**
- `portfolio/target_weights.py:compute_targets` — does NOT die immediately; today's HoldingsTable still calls into it via `nightly_tier1`. Keep behind a feature flag, layer composition framework on top as the new primary recommendation path.
- Recommendation logic per-ticker (`factors/recommend.bucket_for_zscore`) — survives as input to action layer but no longer the user-facing primary signal.
- `frontend/app/(authenticated)/holdings/page.tsx` — stays as inspect tier under `/holdings`. New `/advisor` becomes primary view.

**Missing (to build):**
1. `regime/` module — sector momentum + broad market vol/momentum signals
2. `composition/` module — `(profile, regime) → composition_spec` with sensible defaults
3. `slotting/` module — categorized candidate queries (best / upside / safe / sector-fit / defensive)
4. `diff/` (or composition.diff) — composition_spec ↔ current portfolio
5. `actions/` module — trigger-gated action recommender + state persistence
6. Lazy thesis on-first-surface in `theses/generate.py` extension
7. `/advisor` frontend route + components

**Architectural decisions encoded for this session:**
- Composition framework is **side-by-side** with `target_weights.py` for v1, not a hard rip-out. Existing dashboard keeps working. Switch is at the route level.
- All new modules are **additive** — no breaking changes to repo signatures.
- DB additions go in migrations 0008+ as **CREATE TABLE IF NOT EXISTS** (safe re-apply).
- Action layer **does not call LLMs** in v1 — it's deterministic. LLM only enters via lazy thesis.
- Lazy thesis caps: max 1 LLM call per request, no batch jobs. Budget guard via existing `llm/cost_tracker.py`.

