from __future__ import annotations

import tempfile
from pathlib import Path

from app.database import upsert_embedding
from app.embedder import embed
from app.transcriber import Segment, transcribe

# Group Whisper segments into chunks of at most this many seconds.
CHUNK_SEC = 30.0


def _group_segments(segments: list[Segment]) -> list[tuple[float, float, str]]:
    """Merge consecutive segments into ~CHUNK_SEC windows.

    Returns list of (start_sec, end_sec, combined_text).
    """
    chunks: list[tuple[float, float, str]] = []
    if not segments:
        return chunks

    chunk_start = segments[0]["start"]
    chunk_end = segments[0]["end"]
    texts: list[str] = [segments[0]["text"]]

    for seg in segments[1:]:
        if seg["end"] - chunk_start <= CHUNK_SEC:
            chunk_end = seg["end"]
            texts.append(seg["text"])
        else:
            chunks.append((chunk_start, chunk_end, " ".join(texts)))
            chunk_start = seg["start"]
            chunk_end = seg["end"]
            texts = [seg["text"]]

    chunks.append((chunk_start, chunk_end, " ".join(texts)))
    return chunks


async def process_audio(file_bytes: bytes, storage_path: str) -> int:
    """Transcribe audio, embed each chunk, and persist to DB.

    Returns the number of chunks stored.
    """
    suffix = Path(storage_path).suffix or ".mp3"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = Path(tmp.name)

    try:
        segments = await transcribe(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    chunks = _group_segments(segments)

    for idx, (start_sec, end_sec, text) in enumerate(chunks):
        vector = await embed(text)
        await upsert_embedding(
            modality="audio",
            file_path=storage_path,
            chunk_index=idx,
            embedding=vector,
            transcript=text,
            start_sec=start_sec,
            end_sec=end_sec,
        )

    return len(chunks)
