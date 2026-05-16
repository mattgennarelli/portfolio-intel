# Overnight progress log — 2026-05-15 → 2026-05-16

## TL;DR — morning summary

All 9 layers of the PM Advisor redesign landed overnight. Every layer
committed as its own commit. Test suite went from 55 → 133 passing
(78 new tests, all green). `npm run typecheck` on the frontend is clean.
**No LLM calls were made during the build** (deterministic test path),
so cost spend for the night is $0 — well under the $5 soft target.
**Nothing was pushed.**

### What you can do right now
- `cd backend && source .venv/bin/activate && python -m pytest -q` → 133 passed, 1 skipped.
- Apply migration `0008_action_state.sql` against Supabase (additive, IF NOT EXISTS — safe to re-run).
- Start the dev servers as usual. Open **`/advisor`** in the frontend for the new Whoop-style view. **`/holdings` still works unchanged** as the inspect tier.
- Try a ticker click on the new view — the thesis drawer leads with "what this is", shows stance + factor reasoning deterministically, and offers a single "Generate full thesis" opt-in button if you want the LLM thesis.

### What changed at a glance
| Layer | Module | New unit tests | Cost |
|---|---|---|---|
| 1 | audit notes only | 0 | $0 |
| 2 | `regime/` (signals + service) | 9 | $0 |
| 3 | `composition/` (framework) | 12 | $0 |
| 4 | `slotting/` (rank + service) | 11 | $0 |
| 5 | `diff/` (engine) | 13 | $0 |
| 6 | `actions/types.py` (triggers) | 13 | $0 |
| 7 | `theses/lazy.py` | 10 | $0 |
| 8 | `actions/state.py`, `db/migrations/0008…`, `db/repositories/action_state.py`, `actions/service.py` | 10 | $0 |
| 9 | `api/routes/advisor.py`, `frontend/components/AdvisorView.tsx`, `frontend/app/(authenticated)/advisor/page.tsx`, nav update | — | $0 |
| **Total** | — | **78** | **$0** |

### Key architectural choices made overnight (call out if you'd revisit)
1. **Coexistence, not replacement** — `target_weights.py` + `/holdings` page stayed intact. The advisor lives at `/advisor`. You decide later when to promote it from "primary" view to "only" view.
2. **Migration is additive only** — `0008_action_state.sql` is `CREATE TABLE IF NOT EXISTS`. Nothing destructive. The advisor service soft-fails persistence if the migration isn't applied — read path still works.
3. **LLM strictly opt-in** — only `get_or_generate` reaches the LLM, and it's only callable from `POST /advisor/thesis/{ticker}/generate`. No bulk paths, no nightly job extension.
4. **Pure-first design** — every layer has a pure-function core (no DB, no LLM) that's the tested surface. DB/LLM glue is thin wrappers around the pure core. Makes shadow validation straightforward when you're ready.
5. **Wide bucket thresholds** — regime classification + action triggers use intentionally conservative thresholds (VOL_HIGH_RATIO=1.30, THESIS_COLLAPSE_Z=-1.5, GAP_MIN_SHORTFALL_PCT=3) to avoid day-to-day flicker. Tune these once you have a few days of real shadow output.

### Things deferred (matching `docs/pm-advisor-redesign.md`'s "Deferred" section)
- **Composition snapshots table** — composition changes day-to-day from regime shifts. Right now we only persist the resulting actions, not the composition history. Add `composition_snapshots` next if you want "your model shifted because regime turned defensive on 2026-05-20".
- **Chat narration via LLM** — the AdvisorView narrates deterministically ("X actions on the board. Top: …"). Hooking the existing `/chat` endpoint into the advisor context would let you ask "why are you bearish on Energy?" — straightforward extension, not done.
- **Trade-trigger threshold calibration** — thresholds are sensible defaults, not validated. Shadow run for a few days first.
- **Multi-account composition** — single-account today. Cross-account aggregation is a later phase.
- **Existing `target_weights.py` removal** — still feeding the old holdings page. When you want to retire it, that's a separate PR.

### What to verify in the morning
- `git log --oneline main -10` shows 9 new commits (one per layer + audit).
- `python -m pytest -q` is green.
- `npm run typecheck` is green.
- Open `/advisor`. If the page errors out with "advisor build failed", check that factor scores exist for SPY + sector ETFs (the regime layer needs them).
- The migration file is uncommitted intentionally as part of layer 8 commit — review and apply when you're ready.

---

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

### 2026-05-15 23:32 EDT — Layer 2: Market/regime context
New module `portfolio_intel/regime/`:
- `signals.py` — pure deterministic classifier. Inputs: SPY + sector ETF DataFrames. Outputs: `RegimeSnapshot` (broad_trend up/neutral/down, vol_regime low/normal/high, regime label risk_on/neutral/defensive, sector momentum ranking with top/mid/bottom buckets).
- `service.py` — DB glue. `build_regime_snapshot()` reads from `prices_daily`; `get_regime_snapshot()` memoizes per-day for request paths.
- 9 unit tests cover: classifier truth table, uptrend → risk_on, downtrend → defensive, sector ranking, default-when-empty, serialization shape, insufficient-history fallback. All pass.

Wide bucket thresholds (VOL_HIGH_RATIO=1.30, BROAD_NEUTRAL_BAND=2%) — intentional to keep the regime stable day-to-day. Will tune in shadow validation later.

Test suite: 64 passed, 1 skipped. Layer 2 committed.

### 2026-05-15 23:36 EDT — Layer 3: Composition framework
New module `portfolio_intel/composition/`:
- `framework.py` — pure `(profile, regime) → CompositionSpec` function. Six slot kinds: broad_core, sector_growth, individual_core, individual_upside, defensive, cash.
- RT-curve lookup table (rt=1 → 75% broad + 5% sector; rt=5 → 60/25 default; rt=10 → 35% broad + heavy individual). Regime overlays (risk_on tilts to sector+upside; defensive moves to cash+defensive). Horizon overlays (long → equity, short → cash).
- Sector hint selection: user themes that align with top-momentum sectors get first pick, then plain top-momentum sectors, then mid; excluded sectors filtered out.
- 12 unit tests cover: blank profile defaults, RT monotonicity, regime shifts, theme-driven sector preference, exclusion constraints, invariant that all slot weights sum to 100 ± 0.5 across full RT × regime × horizon grid.

Test suite: 76 passed, 1 skipped. Layer 3 committed.

### 2026-05-15 23:42 EDT — Layer 4: Slot-filling categorizer
New module `portfolio_intel/slotting/`:
- `rank.py` — pure category rankers (broad_core / sector_growth / individual_core / individual_upside / defensive). Each returns a list of `SlotPick` dataclasses with rank, ticker, composite z, reasoning.
- `service.py` — `fill_composition(spec, user_id)` pulls one universe-wide factor_scores+tickers join, dispatches each slot to its ranker. Held tickers loaded separately for the diff engine. Used-ticker exclusion prevents the same ticker filling two slots.
- 11 unit tests cover: canonical broad ETF preference (VTI > SPY even when z lower), sector hint match, large/mega-only filter for individual_core, growth+momentum weighting for upside, defensive canonical-ETF-first then sector fallback, end-to-end fill_composition with no duplicates.

Test suite: 87 passed, 1 skipped. Layer 4 committed.

### 2026-05-15 23:48 EDT — Layer 5: Diff engine
New module `portfolio_intel/diff/`:
- `engine.py` — pure `diff_portfolio(model, holdings)` returns `DiffReport(gaps, misfits, overlaps, holding_fits)`.
- Classification rules: BROAD_CORE tickers → broad_core; canonical defensive ETFs → defensive; ETF whose sector matches a hint → sector_growth; large/mega stock → individual_core; mid/small → individual_upside; defensive-sector → defensive; ETF with no hint match falls back to sector_growth catch-all. User-excluded sectors short-circuit to misfit.
- Gap detection: a slot is "under-filled" when current weight < 50% of target (UNDERFILL_RATIO). Gaps carry the recommended picks AND any tickers already partially in the slot so the action layer can decide between "add to existing" vs "buy new".
- 13 unit tests cover: each classification rule, empty portfolio → all slots gap, overlaps when properly filled, misfit on excluded sector, underfill threshold, jsonable serialization.

Test suite: 100 passed, 1 skipped. Layer 5 committed.

### 2026-05-16 00:02 EDT — Layer 6: Action trigger gate
New module `portfolio_intel/actions/`:
- `types.py` — pure `propose_actions(model, diff, regime, holdings, cash_weight_pct)` returns priority-sorted list of `Action`s.
- Seven trigger functions covering the six triggers from the plan + a slot-gap fallback:
  - `thesis_collapse` (z <= -1.5 → full SELL, priority 10 — supersedes other actions for the same ticker)
  - `misfit_disposal` (holding maps to no slot → SELL, priority 30)
  - `sector_downturn` (held in bottom-bucket sector with z <= -0.5 → TRIM 50%, priority 20)
  - `regime_shift` (defensive regime + risk_weight >= 30% → portfolio-wide REDUCE_RISK, priority 15)
  - `composition_overweight` (slot current > target × 1.5 → TRIM weakest-z member, priority 40)
  - `cash_deployment` (cash overflow + slot gap → DEPLOY_CASH on the picked ticker, priority 25)
  - `slot_gap` (gap with no cash overflow → BUY the slot's top pick, priority 50)
- Each action carries: kind, trigger, ticker, target_slot_kind, magnitude_pct (signed), narrative, alternatives, priority.
- 13 unit tests cover: each trigger fires correctly, thesis collapse supersedes other actions, neutral regime suppresses regime_shift, deploy_cash vs buy decision, weakest-z trim target, priority ordering, no-action when portfolio matches model, jsonable output.

Test suite: 113 passed, 1 skipped. Layer 6 committed.

### 2026-05-16 00:11 EDT — Layer 7: Universe-wide lazy thesis
New module `portfolio_intel/theses/lazy.py`:
- `describe(ticker, meta, score)` — pure deterministic. Builds a `ThesisView` with a "what this is" lead (ETF mandate or stock company description), a stance (STRONG_BUY → STRONG_AVOID from composite z), and factor reasoning from the top-2 |z| factor groups. Used everywhere a ticker can surface without paying for LLM.
- `get_or_describe(ticker, user_id)` — DB-aware. Returns cached current thesis if any (with the deterministic lead prepended); otherwise returns the deterministic view. Never calls LLM.
- `get_or_generate(ticker, user_id, account_id)` — DB-aware. Returns cached if present, otherwise generates ONE thesis via the existing `generate_thesis` flow. Gated for action-surface only — no bulk paths.
- 10 unit tests cover: lead generation for ETFs (sector + diversified), large-cap / mega-cap stock leads, stance table from z, factor reasoning picks strongest |z| signals, no-score fallback, jsonable serialization, pure-function safety.

Budget guard: lazy module is structured so the LLM call is only reachable from `get_or_generate`, and the API integration in layer 9 will only call it on explicit "tell me more" user actions. No nightly bulk regeneration.

Test suite: 123 passed, 1 skipped. Layer 7 committed.

### 2026-05-16 00:19 EDT — Layer 8: Action persistence + memory
New code:
- Migration `0008_action_state.sql` (additive, IF NOT EXISTS): new table tracking proposed actions with state machine (suggested → acted/dismissed/snoozed). Unique on (user_id, dedupe_key) so re-proposals update in place. Indexes on user+state and ticker.
- `portfolio_intel/actions/state.py` — pure `dedupe_key(action)` + `merge_proposals(proposals, existing)`. Decides insert/update/stale + suppresses re-surfacing of acted/dismissed/actively-snoozed proposals. Tested in isolation (no DB).
- `db/repositories/action_state.py` — psycopg wrapper: list_for_user, upsert_from_action (with ON CONFLICT state-preservation so acted/dismissed never get clobbered), mark_state (state transitions), mark_stale (auto-clear of no-longer-proposed rows).
- `actions/service.py` — `build_advisor_view(user_id)` is the single-call API surface. Runs the full pipeline: regime → composition → fill → diff → actions → persist → return `AdvisorView`. Soft-fails persistence so the API still works if migration hasn't run yet.
- 10 unit tests for state module cover: dedup key shape, insert/update/stale decisions, suppression of terminal+active-snooze states, expired-snooze re-surfacing.

Test suite: 133 passed, 1 skipped. Layer 8 committed.

### 2026-05-16 00:28 EDT — Layer 9: Chatbot-first interface scaffolding
Backend:
- `api/routes/advisor.py` — five endpoints mounted under `/advisor`:
  - `GET /view` — single round-trip pipeline (`build_advisor_view`).
  - `GET /thesis/{ticker}` — lazy thesis, deterministic-only (no LLM).
  - `POST /thesis/{ticker}/generate` — opt-in single-LLM-call generation.
  - `POST /actions/{id}/state` — state transitions (acted/dismissed/snoozed).
  - `GET /actions` — list persisted action_state rows.
- Wired into `api/main.py`. Verified all routes mount cleanly.

Frontend:
- `frontend/lib/api.ts` — five new client helpers.
- `frontend/app/(authenticated)/layout.tsx` — added "PM Advisor" as the FIRST nav item (existing Holdings/Universe/etc. remain).
- `frontend/app/(authenticated)/advisor/page.tsx` — server component fetches advisor view; fails open with a clear error if backend can't build.
- `frontend/components/AdvisorView.tsx` — client component renders:
  - One-line portfolio health (value + regime + cash) + dynamic narration sentence.
  - Action chip list with kind-colored badges, narrative, alternatives, and acted/snooze/dismiss buttons that hit `/advisor/actions/{id}/state`.
  - Model composition grid (each slot with rationale + clickable picks).
  - Slide-out thesis drawer — opens on any clickable ticker. Shows the deterministic "what this is" lead, stance, factor reasoning. Surfaces a single-LLM-call "Generate full thesis" button (opt-in only).
- `npm run typecheck` passes cleanly.

Existing dashboard untouched. Roundtrip plan: open `/advisor` to see the new view, `/holdings` still renders the original ADR-011 target-weights view.

Test suite: 133 passed, 1 skipped. Layer 9 committed.

