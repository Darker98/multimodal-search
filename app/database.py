from __future__ import annotations

from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from app.config import get_settings


@lru_cache(maxsize=1)
def get_client() -> Client:
    settings = get_settings()
    return create_client(settings.supabase_url, settings.supabase_key)


async def upsert_embedding(
    *,
    modality: str,
    file_path: str,
    chunk_index: int,
    embedding: list[float],
    content: str | None = None,
    transcript: str | None = None,
    caption: str | None = None,
    start_sec: float | None = None,
    end_sec: float | None = None,
) -> dict[str, Any]:
    client = get_client()
    row = {
        "modality": modality,
        "file_path": file_path,
        "chunk_index": chunk_index,
        "embedding": embedding,
        "content": content,
        "transcript": transcript,
        "caption": caption,
        "start_sec": start_sec,
        "end_sec": end_sec,
    }
    result = client.table("embeddings").insert(row).execute()
    return result.data[0]


async def search_embeddings(
    query_embedding: list[float],
    match_count: int = 5,
    modality_filter: str | None = None,
) -> list[dict[str, Any]]:
    client = get_client()
    params: dict[str, Any] = {
        "query_embedding": query_embedding,
        "match_count": match_count,
    }
    if modality_filter:
        params["modality_filter"] = modality_filter
    result = client.rpc("match_embeddings", params).execute()
    return result.data
