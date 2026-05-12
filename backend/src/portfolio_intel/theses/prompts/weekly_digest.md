# Version: 2026-05-11-1

This is the weekly portfolio digest. The output here is NOT a single-ticker thesis — it's a portfolio-level narrative. For this prompt only, override the schema to:

```json
{
  "headline": "one-sentence summary of the week",
  "bull_case": "what went well this week (2-4 sentences)",
  "bear_case": "what went poorly or what to watch (2-4 sentences)",
  "narrative": "300-500 words: portfolio performance, recommendation changes, top events per holding, sector observations, what to watch next week",
  "thesis_break_conditions": ["portfolio-level break conditions, e.g., 'AI infrastructure sector dropping more than 15% in a single week'"],
  "what_changed_since_last": "summary of week-over-week shifts in recommendations or major events",
  "llm_disagreement": "any holdings where the bucket and the qualitative reading diverge most strongly",
  "key_metrics": {"portfolio_return_pct": 0.0, "alerts_sent": 0, "recommendation_changes": 0},
  "citations": [...]
}
```

Output ONLY the JSON object, no prose before or after.
