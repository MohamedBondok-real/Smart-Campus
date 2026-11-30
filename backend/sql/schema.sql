-- Smart Campus knowledge base (Gemini embedding dimension: 768)
create extension if not exists vector with schema extensions;

create table if not exists public.documents (
  id text primary key,
  regulation_version text not null check (regulation_version in ('2019', '2023')),
  source_title text not null,
  source_url text not null,
  page integer not null,
  content text not null,
  embedding extensions.vector(768) not null,
  created_at timestamptz not null default now()
);

create index if not exists documents_regulation_version_idx
  on public.documents (regulation_version);

create or replace function public.match_documents (
  query_embedding extensions.vector(768),
  filter_regulation_version text,
  match_threshold float default 0.35,
  match_count int default 7
)
returns table (
  id text,
  regulation_version text,
  source_title text,
  source_url text,
  page integer,
  content text,
  similarity float
)
language sql
stable
as $$
  select
    d.id,
    d.regulation_version,
    d.source_title,
    d.source_url,
    d.page,
    d.content,
    (1 - (d.embedding <=> query_embedding))::float as similarity
  from public.documents d
  where d.regulation_version = filter_regulation_version
    and 1 - (d.embedding <=> query_embedding) >= match_threshold
  order by d.embedding <=> query_embedding
  limit least(greatest(match_count, 1), 20);
$$;

-- Keep this table private: only the backend service_role key should access it.
alter table public.documents enable row level security;
