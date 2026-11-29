-- Migration: Create verified_sql table for Verified SQL RAG
-- Run on hrm_ai database (PostgreSQL + pgvector)
-- This table stores human-verified SQL examples for dynamic few-shot retrieval

-- Enable pgvector if not already enabled
CREATE EXTENSION IF NOT EXISTS vector;

-- Verified SQL table
CREATE TABLE IF NOT EXISTS verified_sql (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question TEXT NOT NULL,
    sql TEXT NOT NULL,
    tags TEXT[],
    verified_by TEXT,
    verified_at TIMESTAMP DEFAULT NOW(),
    embedding VECTOR(768),
    created_at TIMESTAMP DEFAULT NOW()
);

-- HNSW index for fast cosine similarity search (requires pgvector 0.5.0+)
CREATE INDEX IF NOT EXISTS verified_sql_embedding_idx
    ON verified_sql USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- GIN index for tag filtering
CREATE INDEX IF NOT EXISTS verified_sql_tags_idx ON verified_sql USING GIN (tags);

-- Optional: index for verified_by and verified_at
CREATE INDEX IF NOT EXISTS verified_sql_verified_by_idx ON verified_sql (verified_by);
CREATE INDEX IF NOT EXISTS verified_sql_verified_at_idx ON verified_sql (verified_at DESC);

-- Comment
COMMENT ON TABLE verified_sql IS 'Human-verified SQL examples for Text-to-SQL few-shot retrieval';
COMMENT ON COLUMN verified_sql.question IS 'Natural language question';
COMMENT ON COLUMN verified_sql.sql IS 'Verified PostgreSQL SQL';
COMMENT ON COLUMN verified_sql.tags IS 'Tags for filtering (e.g., leave, payroll, overtime)';
COMMENT ON COLUMN verified_sql.verified_by IS 'Who verified: human, eval_pipeline, etc.';
COMMENT ON COLUMN verified_sql.embedding IS '768-dim embedding of question (LocalEmbedder)';