-- Smart Campus knowledge base for Neon / PostgreSQL + pgvector.
-- Run this file once in the Neon SQL Editor.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.documents (
    id text PRIMARY KEY,
    regulation_version text NOT NULL
        CHECK (regulation_version IN ('2019', '2023', 'official')),
    source_title text NOT NULL,
    source_url text NOT NULL,
    page integer NOT NULL CHECK (page > 0),
    content text NOT NULL,
    embedding vector(768) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS documents_regulation_version_idx
    ON public.documents (regulation_version);

-- HNSW accelerates cosine-distance retrieval as the knowledge base grows.
CREATE INDEX IF NOT EXISTS documents_embedding_hnsw_idx
    ON public.documents USING hnsw (embedding vector_cosine_ops);
