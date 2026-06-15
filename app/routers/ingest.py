from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import get_settings
from app.storage import upload_file

router = APIRouter()

# MIME prefix → modality label
_MODALITY_MAP: dict[str, str] = {
    "text/": "text",
    "audio/": "audio",
    "video/": "video",
}

# Allowed file extensions as a fallback when content-type is generic
_EXT_MAP: dict[str, str] = {
    ".txt": "text",
    ".md": "text",
    ".mp3": "audio",
    ".wav": "audio",
    ".ogg": "audio",
    ".flac": "audio",
    ".m4a": "audio",
    ".mp4": "video",
    ".mov": "video",
    ".avi": "video",
    ".mkv": "video",
    ".webm": "video",
}


def _detect_modality(content_type: str, filename: str) -> str:
    for prefix, modality in _MODALITY_MAP.items():
        if content_type.startswith(prefix):
            return modality
    ext = Path(filename).suffix.lower()
    if ext in _EXT_MAP:
        return _EXT_MAP[ext]
    raise HTTPException(
        status_code=415,
        detail=f"Unsupported file type: content_type={content_type!r}, ext={ext!r}",
    )


async def _run_pipeline(modality: str, data: bytes, storage_path: str) -> None:
    if modality == "text":
        from app.pipelines.text import process_text
        await process_text(data, storage_path)
    elif modality == "audio":
        from app.pipelines.audio import process_audio
        await process_audio(data, storage_path)
    elif modality == "video":
        from app.pipelines.video import process_video
        await process_video(data, storage_path)


class IngestResponse(BaseModel):
    file_id: str
    storage_path: str
    modality: str
    status: str


@router.post("/ingest", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile,
    background_tasks: BackgroundTasks,
) -> IngestResponse:
    settings = get_settings()

    content_type = file.content_type or "application/octet-stream"
    filename = file.filename or "upload"
    modality = _detect_modality(content_type, filename)

    file_id = str(uuid.uuid4())
    ext = Path(filename).suffix.lower()
    storage_path = f"{modality}/{file_id}{ext}"

    data = await file.read()
    await upload_file(settings.storage_bucket, storage_path, data, content_type)

    background_tasks.add_task(_run_pipeline, modality, data, storage_path)

    return IngestResponse(
        file_id=file_id,
        storage_path=storage_path,
        modality=modality,
        status="queued",
    )
