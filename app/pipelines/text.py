from __future__ import annotations

import tiktoken

from app.config import get_settings
from app.database import upsert_embedding
from app.embedder import embed

_ENCODING = tiktoken.get_encoding("cl100k_base")


def _chunk_text(text: str, max_tokens: int, overlap: int) -> list[str]:
    """Split text into overlapping token-bounded chunks."""
    tokens = _ENCODING.encode(text)
    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        chunks.append(_ENCODING.decode(tokens[start:end]))
        if end == len(tokens):
            break
        start += max_tokens - overlap
    return chunks


async def process_text(file_bytes: bytes, storage_path: str) -> int:
    """Chunk a text file, embed each chunk, and persist to DB.

    Returns the number of chunks stored.
    """
    settings = get_settings()
    text = file_bytes.decode("utf-8", errors="replace").strip()
    if not text:
        return 0

    chunks = _chunk_text(text, settings.chunk_max_tokens, settings.chunk_overlap_tokens)

    for idx, chunk in enumerate(chunks):
        vector = await embed(chunk)
        await upsert_embedding(
            modality="text",
            file_path=storage_path,
            chunk_index=idx,
            embedding=vector,
            content=chunk,
        )

    return len(chunks)
