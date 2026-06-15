-- Enable pgvector extension
create extension if not exists vector;

-- Main embeddings table
create table if not exists embeddings (
    id           uuid primary key default gen_random_uuid(),
    modality     text not null check (modality in ('text', 'audio', 'video')),
    file_path    text not null,
    chunk_index  int  not null default 0,
    start_sec    float,
    end_sec      float,
    transcript   text,
    caption      text,
    content      text,
    embedding    vector(384) not null,
    created_at   timestamptz not null default now()
);

-- HNSW index for fast approximate nearest-neighbour search (cosine distance)
create index if not exists embeddings_embedding_hnsw_idx
    on embeddings
    using hnsw (embedding vector_cosine_ops)
    with (m = 16, ef_construction = 64);

-- Semantic search RPC — returns rows ordered by cosine similarity (highest first)
create or replace function match_embeddings(
    query_embedding   vector(384),
    match_count       int,
    modality_filter   text default null
)
returns table (
    id           uuid,
    modality     text,
    file_path    text,
    chunk_index  int,
    start_sec    float,
    end_sec      float,
    transcript   text,
    caption      text,
    content      text,
    similarity   float
)
language sql stable
as $$
    select
        e.id,
        e.modality,
        e.file_path,
        e.chunk_index,
        e.start_sec,
        e.end_sec,
        e.transcript,
        e.caption,
        e.content,
        1 - (e.embedding <=> query_embedding) as similarity
    from embeddings e
    where modality_filter is null or e.modality = modality_filter
    order by e.embedding <=> query_embedding asc
    limit match_count;
$$;
