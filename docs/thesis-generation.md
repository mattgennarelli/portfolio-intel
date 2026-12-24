# Thesis generation

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How LLM theses are produced, structured, and validated.

## Output schema

Every thesis is a JSON object validated against the Pydantic `Thesis` model in [backend/src/portfolio_intel/theses/schema.py](../backend/src/portfolio_intel/theses/schema.py). Invalid output is retried with the validation error, up to three attempts in all, and then raises.

```json
{
  "headline": "single sentence, 15-25 words",
  "bull_case": "2-4 sentences",
  "bear_case": "2-4 sentences",
  "narrative": "200-400 words explaining factor scores + qualitative context",
  "thesis_break_conditions": ["specific measurable condition", "..."],
  "what_changed_since_last": "paragraph if prior thesis exists, else null",
  "llm_disagreement": "paragraph if LLM disagrees with factor model, else null",
  "key_metrics": {"metric_name": value},
  "citations": [
    {"type": "sec_filing|news|earnings_transcript|analyst_report",
     "url": "...", "excerpt": "<15 words", "published_at": "ISO date"}
  ]
}
```

The `recommendation` and `confidence` fields are written to the row by the factor engine, not the LLM. The LLM does not see them as fields it can fill — they're inputs in the prompt context.

## Context build

For each ticker, the context build (`theses/context.py`) assembles:

| Section | Source | Notes |
|---|---|---|
| Identity | `tickers` | Name, sector, industry, market cap |
| Factor scores | `factor_scores` (latest) | All 6 group z-scores + composite + bucket + confidence |
| SHAP attributions (Phase 2 ML) | computed | Top-N feature contributions to bucket |
| Recent SEC filings | `edgartools` | Form type, date and link. No filing text |
| Recent news | `news_articles` | Last 30 days, deduped, ranked by source quality |
| Earnings transcripts (Phase 2) | FMP | Last 2 quarters, key Q&A excerpts |
| Analyst rating changes | Finnhub | Last 90 days |
| Insider transactions | EDGAR Form 4 | Last 90 days, C-suite weighted |
| Congressional trades | Quiver (P1.5) | Last 180 days |
| Prior thesis | `theses` | Most recent for diff context |
| User profile overlay | `user_profiles`, `user_ticker_overrides` | Themes, constraints, conviction overrides, thesis-break conditions user stated |
| Position state | `positions` | Shares, cost basis, current weight vs target |
| Tier and account | `ticker_tiers`, `accounts` | Influences depth and prompt selection |

## Prompt selection

Different prompts for different situations:

| Situation | Prompt | Model |
|---|---|---|
| Tier 1 nightly refresh (no event) | `tier1_deep.md` | Sonnet 4.6 |
| Tier 1 event-triggered regeneration | `event_triggered.md` | Opus 4.7 |
| Tier 2 thesis on promotion | `tier2_standard.md` | Sonnet 4.6 (sync) |
| Weekly digest | `weekly_digest.md` | Opus 4.7 |
| Disagreement reflection | `disagreement.md` | Opus 4.7 (rare, on user request) |

All prompts use the same system prompt (`system_prompt.md`) which defines role, constraints, schema, and quality bar. The system prompt is cached — see [cost-optimization.md](./cost-optimization.md).

## Prior-thesis diff

When a prior thesis exists, the LLM receives both the prior and the current context. It populates `what_changed_since_last` explicitly. This avoids the failure mode where regenerated theses look identical to prior ones — the diff is explicit and visible.

The diff prompt instructs:
- If nothing material changed, say so directly: "Prior thesis remains; the recent earnings beat reaffirmed the path on margin expansion."
- If something material changed, identify what specifically and what it implies for thesis-break conditions

## Disagreement flag

The `llm_disagreement` field is the most novel output. The prompt explicitly instructs:

> Flag disagreement when:
> - Factor model is bullish but recent qualitative data suggests deteriorating fundamentals not yet in numbers
> - Factor model is bearish but a narrative shift, regulatory development, or competitive change suggests turnaround
> - Model is confident but company is in transition (M&A, leadership change, business model pivot)
> - Pre-revenue or speculative name driven by binary milestones the model can't quantify

The dashboard surfaces disagreements prominently. Telegram alerts include disagreement in the alert body when present.

## Citations and grounding

The model cites sources from the list it is given: news headlines and filing metadata. It does not read filing text. The evals check that cited URLs were in that list. They do not check every claim or figure.

## Validation

1. Extract the JSON and validate it against the Pydantic schema; retry on failure.
2. The recommendation stored with the thesis comes from the factor engine, not the model.
3. The previous thesis for the same ticker and account is marked superseded.
