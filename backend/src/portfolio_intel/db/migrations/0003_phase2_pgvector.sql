-- ============================================================================
-- 0003_phase2_pgvector.sql
-- Phase 2: Enable pgvector for RAG over filings. Apply when Phase 2 begins.
-- See ADRs/008-supabase-pgvector-over-pinecone.md.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- Filing chunks with contextual embeddings (Anthropic Contextual Retrieval)
CREATE TABLE filing_chunks (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker          TEXT NOT NULL REFERENCES tickers(ticker),
  filing_url      TEXT NOT NULL,
  filing_type     TEXT NOT NULL,
  filing_date     DATE NOT NULL,
  section         TEXT,
  chunk_index     INTEGER NOT NULL,
  chunk_text      TEXT NOT NULL,
  context_blurb   TEXT,
  embedding       halfvec(1536),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_filing_chunks_ticker ON filing_chunks(ticker, filing_date DESC);
CREATE INDEX idx_filing_chunks_embedding
  ON filing_chunks USING hnsw (embedding halfvec_cosine_ops)
  WITH (m = 16, ef_construction = 64);

-- Earnings transcript chunks (Phase 2 with FMP)
CREATE TABLE transcript_chunks (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker          TEXT NOT NULL REFERENCES tickers(ticker),
  fiscal_period   TEXT NOT NULL,
  fiscal_year     INTEGER NOT NULL,
  call_date       DATE NOT NULL,
  speaker         TEXT,
  segment         TEXT,
  chunk_index     INTEGER NOT NULL,
  chunk_text      TEXT NOT NULL,
  context_blurb   TEXT,
  embedding       halfvec(1536),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_transcript_chunks_ticker ON transcript_chunks(ticker, call_date DESC);
CREATE INDEX idx_transcript_chunks_embedding
  ON transcript_chunks USING hnsw (embedding halfvec_cosine_ops)
  WITH (m = 16, ef_construction = 64);
