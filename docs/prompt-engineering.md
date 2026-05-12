# Prompt engineering

How prompts are structured, versioned, and evaluated. For specific thesis-generation prompts, see [thesis-generation.md](./thesis-generation.md). For caching strategy, see [cost-optimization.md](./cost-optimization.md).

## Principles

1. **Schema-first.** Every prompt that produces structured output declares the schema in the prompt body and validates with Pydantic post-call. JSON parse failures retry with a schema-correction prompt that includes the parse error.
2. **System prompt is cached.** All thesis-generation prompts share a single system prompt that defines role, constraints, schema, and quality bar. Cached on every call (5-min TTL refresh per call). The system prompt is in `backend/src/portfolio_intel/theses/prompts/system_prompt.md` and loaded once per process.
3. **Per-ticker context is cached.** Ticker identity, sector, recent filings excerpts that change weekly or less are cached separately from the dynamic context (latest factor scores, latest events).
4. **Versioned.** Each prompt file has a `# Version: YYYY-MM-DD-N` header. Changing a prompt creates a new version, triggers an eval run, and is logged.

## Prompt file structure

```
# Version: 2026-05-11-1
# Owner: theses
# Cached: yes (system prompt + per-ticker context blocks)
# Schema: backend/src/portfolio_intel/theses/schema.py:Thesis
# Eval gate: backend/tests/evals/gold_set.yaml (citation, hallucination, recommendation_appropriateness)

<prompt body>
```

## Caching breakpoints

Anthropic prompt caching has a 5-minute TTL. The cache hit rate matters most for high-volume calls. For thesis generation:

```
[CACHED] system prompt (~1.5K tokens)
[CACHED] per-ticker static context block (~3-8K tokens, refreshed weekly)
[NOT CACHED] dynamic context: latest factor scores, recent events, latest news (~1-3K tokens)
[NOT CACHED] user-specific overlay: profile, overrides (~0.5-1K tokens)
[NOT CACHED] task-specific instructions (~0.5K tokens)
```

For nightly Tier 1 batch runs, cache hit on system prompt is ~100% (one cache write per process, all subsequent calls hit). Cache hit on per-ticker context is ~100% within a week (refreshed when filings or fundamentals change).

## Retry strategy

Three failure modes:
1. **JSON parse error**: retry once with the original error included as a correction instruction
2. **Schema validation error**: retry once with the specific field error
3. **Empty or refusal**: log, mark thesis `status='rejected'`, no retry

Retries do not double-charge — the second call is shorter and cached.

## Eval-gated changes

Changing a prompt under `theses/prompts/` triggers the CI eval workflow. The workflow runs the gold set against the new prompt and reports per-case pass/fail diff vs the prior prompt version. Regressions on any case block the merge.

The gold set is 40+ cases covering:
- Citation correctness (random factual claim → verify against cited source)
- Hallucination detection (claim made → not in any cited source → fail)
- Recommendation appropriateness (LLM did not override factor bucket)
- Disagreement flagging (genuine disagreement → flagged; no disagreement → null)
- Length and structure (headline 15-25 words, narrative 200-400 words, etc.)

## Model routing

| Task | Model | Rationale |
|---|---|---|
| News classification (relevant/not, material/not) | Haiku 4.5 | High-volume, simple classification, low cost |
| Event materiality scoring | Haiku 4.5 | Same |
| Narrative take clustering (P2 social) | Haiku 4.5 | Volume |
| Tier 1 nightly thesis (no event) | Sonnet 4.6 via Batch | Quality with 50% Batch discount |
| Tier 2 watchlist thesis (sync) | Sonnet 4.6 | Quality, latency matters for user-facing |
| Tier 1 event-triggered deep thesis | Opus 4.7 | Highest quality on rare, important events |
| Weekly digest | Opus 4.7 | Single high-stakes call, breadth of context |
| Dashboard chat (interactive) | Sonnet 4.6 | Quality + reasonable latency |

## Anthropic Contextual Retrieval (Phase 2)

For RAG over filings, each chunk gets a Haiku-generated context blurb prepended before embedding. Format:

```
[Document context: {doc_metadata}]
[Section context: {section_summary}]

{chunk_text}
```

Anthropic's published benchmarks show 35-49% retrieval failure reduction. Implementation in `backend/src/portfolio_intel/data/edgar_client.py` (Phase 2 expansion).

## Prompt change log

Every prompt change creates an entry in `eval_runs` with the prior version, new version, gold-set diff, and decision (deploy / rollback / iterate). This is the prompt-engineering equivalent of git commits — an audit trail of why each prompt looks the way it does.
