# ADR 011 — Computed target weights from profile + conviction (rev 5)

**Status:** Accepted
**Date:** 2026-05-13

## Context
Target weights for held positions must reflect what a portfolio manager would actually recommend — not a flat equal-weight slice of the user's existing names. A beginning investor cannot reasonably hand-pick a target weight per ticker, and the original schema's user-entered `target_weight_pct` contradicts the "proxy PM" framing.

The system must compute targets that are:
1. **Absolute, not relative shares.** A ticker's target weight depends on its own role, conviction signal, and the user's profile — *not* on how many other tickers happen to be in the portfolio. Adding a 9th holding cannot dilute the other 8; it gets its own target on top.
2. **Sensitive to risk tolerance** in shape, not just degree. A high-risk investor materially under-weights broad ETFs and concentrates in individual conviction names.
3. **Sensitive to time horizon** independently. A long-term investor preserves a broad-market anchor even at high risk; a short-term aggressive investor minimizes it.
4. **Proportional in theme exposure.** Tickers are not single-theme — DEMA is mostly ai/tech with a defense slice, DEMF is mostly quantum with a tech adjacency. The model must weight conviction tilts by each ticker's actual theme mix.
5. **Driven by both system priors and user conviction.** A PM knows tech is more mature than quantum even if the user is bullish on quantum; both views compose into the final tilt.
6. **Soft-capped via user profile**, not hardcoded constants. The user sets per-position and per-sector ceilings; the system honors them as defaults but exposes them for tuning.

## Decision

`target_weight_pct` is computed per ticker as:

```
target(ticker) = role_base(rt) × horizon_mult(role) × conviction_mult(z, rt) × theme_mult(ticker, profile)
```

with no normalization across positions. The sum across a portfolio can be <100% (cash headroom) or >100% (over-allocated → must rotate).

### Role bases (interpolated linearly by risk_tolerance)

| Role | rt=1 base | rt=10 base |
|---|---|---|
| broad_etf  | 50% | 12% |
| sector_etf |  8% | 15% |
| mega       |  3% |  7% |
| large      |  2% |  8% |
| mid        | 1.0% | 6% |
| small      | 0.5% | 4.5% |

Role assignment:
- `is_etf = TRUE` and ticker ∈ BROAD_ETFS (VTI, VOO, VT, SPY, IVV, VXUS, BND, AGG, VEA, VWO) → `broad_etf`
- `is_etf = TRUE` otherwise → `sector_etf`
- non-ETF, `market_cap_bucket` ∈ {mega, large, mid, small/micro} → corresponding bucket
- Unknown → defaults to `large`

### Horizon multipliers (per role-class)

| Role class | short | medium | long |
|---|---|---|---|
| broad_etf  | 0.50 | 1.00 | 1.30 |
| sector_etf | 1.10 | 1.00 | 1.00 |
| individual | 1.20 | 1.00 | 0.95 |

Long horizon preserves the broad ETF anchor; short horizon collapses it and slightly amplifies individual / tactical names.

### Conviction multiplier

```
band = 0.15 + 0.10 × (rt - 1) / 9        # 0.15 at rt=1, ~0.25 at rt=10
conviction_mult = clamp(1 + band × z, 0.5, 1.8)
```

Wider band at higher risk tolerance — high-rt users trust the signal more. Asymmetric clamp prevents catastrophic over- or under-weight on a single outlier z.

### Theme multiplier (proportional, two-layer)

Each ticker has `theme_weights` JSONB (sums to ~1.0). System defines baseline theme weights reflecting PM-style risk/maturity priors; the user defines per-theme conviction multipliers.

```
theme_mult(ticker) = Σ over themes [share × clamp(system_base[theme] × user_conviction[theme], 1.0, 1.6)]
```

#### System theme baselines

| Theme | Weight | Reasoning |
|---|---|---|
| ai/tech, semis | 1.30 | Mature growth, clear winners |
| defense | 1.25 | Cyclically resilient, government contracts |
| biotech | 1.20 | High upside, binary outcomes |
| space, nuclear | 1.20 | High upside, less mature |
| esg | 1.15 | Long-term tailwind |
| crypto, quantum | 1.10 | Speculative, early stage |
| energy, finance, industrial | 1.10 | Standard cyclical |
| healthcare | 1.15 | Defensive growth |
| sports, consumer, real_estate | 1.05 | Cyclical consumer |
| broad / unclassified | 1.00 | Neutral |

User conviction is stored on `user_profiles.themes` as `{theme: multiplier}`, e.g. `{"ai/tech": 1.0, "quantum": 1.5, "space": 1.3}`. Default for missing themes is 1.0.

### Theme classification

Ticker `theme_weights` is populated lazily by an LLM classifier (`portfolio.theme_classifier`) at:
- Tier 2 promotion (anomaly scanner)
- Tier 1 entry (user adds to holdings)
- On-demand from dashboard chat (user asks about a specific ticker)

The classifier sends the company name + business description (yfinance `longBusinessSummary`) to Haiku 4.5 with a structured output schema, receives `{theme: share, ...}` with shares summing to 1.0 plus a confidence score. Persisted in `tickers.theme_weights` (cached forever; refreshed only on company-change events).

The universe (~3000 tickers in tier 3) is *not* classified pre-emptively — composite z-scores are theme-independent, so universe scoring works without theme tags. Classification fires only when a ticker enters a sized-recommendation path.

### Caps (soft, profile-driven)

- `user_profiles.max_single_position_pct` (default 25): clip non-ETF positions
- `user_profiles.max_etf_position_pct` (new field, default 50): clip ETF positions
- `user_profiles.max_sector_pct` (default 40): scale down positions in over-cap sectors

Users can tune these in their profile. Defaults are sensible PM-style ceilings; the system honors but does not enforce them rigidly — over-cap targets are clipped and the overflow surfaces as cash headroom.

### Position size override

`user_ticker_overrides.position_size_override` remains the manual escape hatch. When set, it bypasses the entire formula and forces that weight.

## Rationale

- **Absolute targets** preserve the property that adding a new ticker doesn't dilute existing ones. The system can answer "what fraction should I own of AMD?" without knowing the rest of the portfolio.
- **Sum signal**: when the sum exceeds 100%, the surface tells the user they must choose. When the sum is <100%, the remainder is cash headroom — a real PM-style guidance signal.
- **Proportional themes** capture the fact that real companies span multiple thematic categories with different weights. A binary "matches/doesn't match" tag would over-boost DEMA's quantum exposure (which is small) and under-boost a sector ETF's tech exposure (which is essentially 100%).
- **System + user theme stacking** reflects how a PM actually thinks: "my baseline view says X, but you also want to lean Y, so I'll tilt to (X × Y) up to a reasonable cap."
- **Lazy LLM classification** keeps costs negligible (~$0.0003/ticker) and the architecture only spends compute on tickers that need sized recommendations.
- **Horizon as separate axis** distinguishes "long-term aggressive" from "short-term trader aggressive" — same risk tolerance, very different allocation shape.

## Consequences

- `positions.target_weight_pct` becomes a derived cache, refreshed on each factor score recompute for the account.
- New columns: `tickers.theme_weights`, `tickers.theme_classifier_version`, `tickers.theme_classified_at`, `user_ticker_overrides.theme_weights`. Migration `0004_theme_weights.sql`.
- Drift events fire against the conviction-aware target; "let winners run" is a natural consequence because rising z lifts the target.
- Recommendation surface (alerts + dashboard) must translate target % into concrete $ and shares so the user sees actionable values, not abstract percentages.
- A future ADR may add scaling-in logic, tax-lot-aware target adjustments, and cross-account rebalancing.

## Out of scope (Phase 2+)

- Mean-variance optimization or Black-Litterman. v0 uses a transparent multiplicative formula.
- Universe-wide theme analytics ("show me all stocks tagged 'quantum'"). Lazy classification means universe coverage grows over time as anomalies promote.
- Re-classification cadence. v0 caches forever; Phase 2 adds refresh on 10-K / business-change events.
- Theme suggestion engine ("you might want to add a biotech theme"). v0 takes user themes as input.

## Out of scope: explicit non-decisions

- **Themes are not exclusion lists.** ESG / sin-stock exclusions go in `user_profiles.constraints`, not `themes`. A user-set theme multiplier of 0.0 is allowed but means "neutralize," not "exclude."
- **Theme baselines are not user-tunable in v0.** They reflect the system's PM-style priors. Phase 2 may expose them.
