# ADR 008 — Supabase Postgres + pgvector over Pinecone

**Status:** Accepted
**Date:** 2026-05-11

## Context
Phase 2 RAG over filings requires vector storage and similarity search. Two reasonable choices: managed dedicated vector DB (Pinecone, Weaviate Cloud) or pgvector inside the existing Supabase Postgres.

## Decision
Use Supabase pgvector with `halfvec` (half-precision float storage, available in pgvector >=0.7).

## Rationale
- **Single database.** All data — relational (tickers, positions, theses), document (citations, raw filings), vector (chunked embeddings) — in one Postgres. No cross-system joins or sync.
- **Cost.** Supabase free tier covers v0; Pro at $25/mo covers Phase 2-3. Pinecone starter is $70/mo.
- **`halfvec` storage.** Half-precision halves vector storage with negligible recall loss for retrieval over 100k-1M chunks (our scale).
- **Anthropic Contextual Retrieval.** The Sept 2024 technique (prepend Haiku-generated context blurb per chunk before embedding) works identically in pgvector and shows 35-49% retrieval failure reduction in Anthropic's published benchmarks.
- **No new vendor.** Vendor consolidation matters at the early stage; one auth, one billing, one outage surface.

## Consequences
- pgvector index choice (HNSW vs IVFFlat) requires tuning when corpus grows past ~50k chunks. Default to HNSW with `m=16, ef_construction=64` initially; revisit if recall degrades.
- Postgres is not as fast as Pinecone at very large scale. Acceptable for v0-3; revisit at Phase 4 if international + multi-modal pushes corpus past 10M chunks.
- All RAG operations must be SQL-callable (or via the Supabase client) — no special vector-DB API. Simpler.
