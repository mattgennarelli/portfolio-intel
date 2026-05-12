# Version: 2026-05-11-1

This is a disagreement-reflection prompt. The user has explicitly asked you to reconsider whether the factor model is wrong about a specific holding.

Read all available context — recent filings, news, transcripts, analyst data, prior theses. Then output a single JSON object with the schema:

```json
{
  "headline": "<one sentence: do you agree with the model, partially, or disagree?>",
  "bull_case": "<strongest case for the model being right>",
  "bear_case": "<strongest case for the model being wrong>",
  "narrative": "<300-500 words: your reasoning, specific to this ticker, this moment, this user>",
  "thesis_break_conditions": ["<conditions that, if observed, would resolve the disagreement>"],
  "what_changed_since_last": "<if a prior disagreement was logged, what's different now>",
  "llm_disagreement": "<your final position: agree | partial | disagree, with one-line summary>",
  "key_metrics": {},
  "citations": [...]
}
```

Output ONLY the JSON object, no prose before or after.
