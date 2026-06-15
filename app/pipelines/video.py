from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import ffmpeg

from app.config import get_settings
from app.database import upsert_embedding
from app.embedder import embed
from app.transcriber import Segment, transcribe

# ---------------------------------------------------------------------------
# Frame captioning — imported lazily so BLIP-2 weights are only loaded when
# a video is actually processed.
# ---------------------------------------------------------------------------

def _caption_frames_blip2(frame_paths: list[Path]) -> list[str]:
    from PIL import Image
    from transformers import BlipForConditionalGeneration, BlipProcessor
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[video] loading BLIP captioning model on {device}...")
    processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
    model = BlipForConditionalGeneration.from_pretrained(
        "Salesforce/blip-image-captioning-base"
    ).to(device)

    captions: list[str] = []
    for fp in frame_paths:
        image = Image.open(fp).convert("RGB")
        inputs = processor(images=image, return_tensors="pt").to(device)
        with torch.no_grad():
            ids = model.generate(**inputs, max_new_tokens=50)
        captions.append(processor.decode(ids[0], skip_special_tokens=True).strip())
    return captions


def _caption_frames_openai_vision(frame_paths: list[Path]) -> list[str]:
    import base64
    from openai import OpenAI

    client = OpenAI()
    captions: list[str] = []
    for fp in frame_paths:
        b64 = base64.b64encode(fp.read_bytes()).decode()
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                    {"type": "text", "text": "Describe this image in one concise sentence."},
                ],
            }],
            max_tokens=80,
        )
        captions.append(response.choices[0].message.content.strip())
    return captions


async def _caption_frames(frame_paths: list[Path]) -> list[str]:
    backend = get_settings().caption_backend
    if backend == "openai_vision":
        fn = _caption_frames_openai_vision
    else:
        fn = _caption_frames_blip2
    return await asyncio.to_thread(fn, frame_paths)


# ---------------------------------------------------------------------------
# FFmpeg helpers
# ---------------------------------------------------------------------------

def _extract_audio_sync(video_path: Path, out_path: Path) -> None:
    (
        ffmpeg
        .input(str(video_path))
        .output(str(out_path), ac=1, ar=16000, vn=None, acodec="pcm_s16le")
        .overwrite_output()
        .run(quiet=True)
    )


def _extract_frames_sync(video_path: Path, out_dir: Path, interval: int) -> list[Path]:
    (
        ffmpeg
        .input(str(video_path))
        .filter("fps", fps=f"1/{interval}")
        .output(str(out_dir / "frame_%04d.jpg"), vsync="vfr")
        .overwrite_output()
        .run(quiet=True)
    )
    return sorted(out_dir.glob("frame_*.jpg"))


# ---------------------------------------------------------------------------
# Chunk builder
# ---------------------------------------------------------------------------

def _build_chunks(
    segments: list[Segment],
    frame_paths: list[Path],
    captions: list[str],
    interval: int,
) -> list[tuple[float, float, str, str]]:
    """Merge transcript segments + frame captions into per-interval windows.

    Returns list of (start_sec, end_sec, transcript_text, caption).
    """
    frame_captions: dict[int, str] = {
        idx * interval: cap for idx, cap in enumerate(captions)
    }

    chunks: list[tuple[float, float, str, str]] = []
    if not segments:
        return chunks

    chunk_start = segments[0]["start"]
    chunk_end = segments[0]["end"]
    texts: list[str] = [segments[0]["text"]]
    CHUNK_SEC = 30.0

    def _flush(start: float, end: float, segs: list[str]) -> None:
        window_start = int(start // interval) * interval
        cap = frame_captions.get(window_start, "")
        chunks.append((start, end, " ".join(segs), cap))

    for seg in segments[1:]:
        if seg["end"] - chunk_start <= CHUNK_SEC:
            chunk_end = seg["end"]
            texts.append(seg["text"])
        else:
            _flush(chunk_start, chunk_end, texts)
            chunk_start = seg["start"]
            chunk_end = seg["end"]
            texts = [seg["text"]]

    _flush(chunk_start, chunk_end, texts)
    return chunks


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def process_video(file_bytes: bytes, storage_path: str) -> int:
    """Extract audio + frames, transcribe via Groq, caption frames, embed and store.

    Returns the number of chunks stored.
    """
    import traceback
    print(f"[video] starting pipeline for {storage_path}")
    try:
        return await _process_video_inner(file_bytes, storage_path)
    except Exception as e:
        print(f"[video] PIPELINE FAILED: {e}")
        traceback.print_exc()
        raise


async def _process_video_inner(file_bytes: bytes, storage_path: str) -> int:
    settings = get_settings()
    interval = settings.frame_interval_sec

    suffix = Path(storage_path).suffix or ".mp4"

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        video_path = tmp / f"input{suffix}"
        audio_path = tmp / "audio.wav"
        frames_dir = tmp / "frames"
        frames_dir.mkdir()

        video_path.write_bytes(file_bytes)

        print("[video] extracting audio and frames...")
        await asyncio.gather(
            asyncio.to_thread(_extract_audio_sync, video_path, audio_path),
            asyncio.to_thread(_extract_frames_sync, video_path, frames_dir, interval),
        )

        frame_paths = sorted(frames_dir.glob("frame_*.jpg"))
        print(f"[video] extracted {len(frame_paths)} frames")

        print("[video] transcribing and captioning...")
        segments, captions = await asyncio.gather(
            transcribe(audio_path),
            _caption_frames(frame_paths),
        )
        print(f"[video] got {len(segments)} transcript segments, {len(captions)} captions")

        chunks = _build_chunks(segments, frame_paths, captions, interval)
        print(f"[video] built {len(chunks)} chunks")

        for idx, (start_sec, end_sec, transcript, caption) in enumerate(chunks):
            combined = f"{caption} {transcript}".strip()
            vector = await embed(combined)
            await upsert_embedding(
                modality="video",
                file_path=storage_path,
                chunk_index=idx,
                embedding=vector,
                transcript=transcript,
                caption=caption,
                start_sec=start_sec,
                end_sec=end_sec,
            )

        print(f"[video] done — stored {len(chunks)} embeddings")
    return len(chunks)
