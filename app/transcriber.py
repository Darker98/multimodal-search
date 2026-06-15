from __future__ import annotations

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from groq import Groq

from app.config import get_settings

GROQ_MODEL = "whisper-large-v3"


class Segment(TypedDict):
    start: float
    end: float
    text: str


@lru_cache(maxsize=1)
def _get_client() -> Groq:
    return Groq(api_key=get_settings().groq_api_key)


def _transcribe_sync(audio_path: Path) -> list[Segment]:
    client = _get_client()
    with audio_path.open("rb") as f:
        response = client.audio.transcriptions.create(
            model=GROQ_MODEL,
            file=f,
            response_format="verbose_json",
        )
    segments: list[Segment] = [
        {"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip()}
        for s in (response.segments or [])
    ]
    return segments


async def transcribe(audio_path: Path) -> list[Segment]:
    """Return Whisper segments [{start, end, text}, ...] via Groq API."""
    return await asyncio.to_thread(_transcribe_sync, audio_path)
