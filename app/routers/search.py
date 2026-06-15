from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.config import get_settings
from app.database import search_embeddings
from app.embedder import embed
from app.storage import get_signed_url

router = APIRouter()

Modality = Literal["text", "audio", "video"]


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=50)
    modality: Modality | None = None


class SearchResult(BaseModel):
    id: str
    modality: str
    file_path: str
    chunk_index: int
    similarity: float
    content: str | None
    transcript: str | None
    caption: str | None
    start_sec: float | None
    end_sec: float | None
    file_url: str | None


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]


@router.post("/search", response_model=SearchResponse)
async def search(body: SearchRequest) -> SearchResponse:
    settings = get_settings()

    query_vector = await embed(body.query)
    rows = await search_embeddings(
        query_embedding=query_vector,
        match_count=body.top_k,
        modality_filter=body.modality,
    )

    results: list[SearchResult] = []
    for row in rows:
        try:
            file_url = await get_signed_url(settings.storage_bucket, row["file_path"])
        except Exception:
            file_url = None

        results.append(
            SearchResult(
                id=str(row["id"]),
                modality=row["modality"],
                file_path=row["file_path"],
                chunk_index=row["chunk_index"],
                similarity=round(float(row["similarity"]), 4),
                content=row.get("content"),
                transcript=row.get("transcript"),
                caption=row.get("caption"),
                start_sec=row.get("start_sec"),
                end_sec=row.get("end_sec"),
                file_url=file_url,
            )
        )

    return SearchResponse(query=body.query, results=results)
