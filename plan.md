# Multi-Modal AI Embedding System — Build Plan

## Project Overview

A FastAPI + Supabase backend that ingests text, audio, and video files,
generates vector embeddings for each, and exposes a semantic search API
that returns the most relevant content across all modalities from a single
natural language query.

---

## Stack

| Layer | Tool |
|---|---|
| API framework | FastAPI + Uvicorn |
| Vector DB | Supabase (Postgres + pgvector) |
| File storage | Supabase Storage |
| Embeddings | OpenAI `text-embedding-3-small` (1536-dim) |
| Audio transcription | OpenAI Whisper (via `openai-whisper` or API) |
| Video processing | FFmpeg + `ffmpeg-python` |
| Frame captioning | BLIP-2 via `transformers` (or OpenAI Vision API) |
| Supabase client | `supabase-py` |
| Config | `python-dotenv` |
| Frontend | React (Vite) + Tailwind CSS |
| Testing | `pytest` + `httpx` |

---

## Milestone 1 — Project Scaffold & Supabase Setup

**Goal:** Runnable FastAPI app connected to Supabase with the DB schema in place.

### Tasks
- [ ] Initialise repo with `uv` or `pip` + `requirements.txt`
- [ ] Create `.env` with `SUPABASE_URL`, `SUPABASE_KEY`, `OPENAI_API_KEY`
- [ ] Write `sql/init.sql`:
  - Enable `pgvector` extension
  - Create `embeddings` table: `id, modality, file_path, chunk_index, start_sec, end_sec, transcript, caption, content, embedding vector(1536), created_at`
  - Create HNSW index on `embedding` column
  - Create `match_embeddings` Postgres RPC function (cosine similarity, parameterised `match_count`)
- [ ] Write `app/config.py` — load and validate env vars at startup
- [ ] Write `app/database.py` — `supabase-py` singleton, `upsert_embedding()`, `search_embeddings()` helpers
- [ ] Write `app/main.py` — bare FastAPI app, health check route `GET /health`
- [ ] Verify: `uvicorn app.main:app --reload` starts and `/health` returns `{"status": "ok"}`

### Deliverable
`GET /health` returns 200. Supabase table exists and is queryable.

---

## Milestone 2 — Supabase Storage + File Upload Route

**Goal:** Accept file uploads via API and persist raw files to Supabase Storage.

### Tasks
- [ ] Create Supabase Storage bucket `media` (public or private — private preferred)
- [ ] Write `app/storage.py`:
  - `upload_file(bucket, path, bytes) -> str` — returns storage path
  - `get_signed_url(path, expires_in=3600) -> str`
- [ ] Write `app/routers/ingest.py` — `POST /ingest` accepts multipart `file` upload:
  - Detect MIME type → set `modality` (`text/plain`, `audio/*`, `video/*`)
  - Upload raw file to Storage
  - Return `{"file_id": ..., "modality": ..., "status": "queued"}`
- [ ] Register router in `main.py`
- [ ] Verify: upload a `.txt`, `.mp3`, and `.mp4` via `curl` or the Swagger UI

### Deliverable
Files appear in Supabase Storage bucket after `POST /ingest`.

---

## Milestone 3 — Text Ingestion Pipeline

**Goal:** Ingest a text file, chunk it, embed each chunk, store in `embeddings`.

### Tasks
- [ ] Write `app/embedder.py`:
  - `embed(text: str) -> list[float]` — calls OpenAI embeddings API
  - Handle rate limits with exponential backoff
- [ ] Write `app/pipelines/text.py` — `process_text(file_path, storage_path)`:
  - Download file bytes from Storage
  - Split into chunks (≈500 tokens, 50-token overlap) using `tiktoken`
  - For each chunk: call `embed()`, call `upsert_embedding()` with `modality="text"`, `content=chunk`, `chunk_index=i`
- [ ] Wire pipeline into `/ingest` route — call async after upload
- [ ] Verify: upload a `.txt` file → rows appear in `embeddings` table with non-null vectors

### Deliverable
Text files fully indexed in `embeddings` after upload.

---

## Milestone 4 — Audio Ingestion Pipeline

**Goal:** Ingest an audio file, transcribe it with Whisper, embed transcript chunks with timestamps.

### Tasks
- [ ] Add `openai-whisper` (or use OpenAI Whisper API) to requirements
- [ ] Write `app/pipelines/audio.py` — `process_audio(file_path, storage_path)`:
  - Download audio bytes, write to temp file
  - Run Whisper — get back segments with `start`, `end`, `text`
  - Group segments into chunks (≈30s or ≈300 tokens)
  - For each chunk: embed transcript text, upsert with `modality="audio"`, `start_sec`, `end_sec`, `transcript`
  - Clean up temp file
- [ ] Wire into `/ingest` route for audio MIME types
- [ ] Verify: upload an `.mp3` → rows in `embeddings` with `transcript` and `start_sec` populated

### Deliverable
Audio files indexed with per-segment timestamps.

---

## Milestone 5 — Video Ingestion Pipeline

**Goal:** Ingest a video file, extract audio track + keyframes, transcribe audio, caption frames, embed everything.

### Tasks
- [ ] Add `ffmpeg-python`, `Pillow`, `transformers` (for BLIP-2) to requirements
- [ ] Write `app/pipelines/video.py` — `process_video(file_path, storage_path)`:
  - Extract audio track with FFmpeg → temp `.wav`
  - Run Whisper on audio → timestamped transcript chunks
  - Extract 1 keyframe per N seconds (e.g. every 10s) with FFmpeg
  - For each keyframe: run BLIP-2 (or OpenAI Vision) to generate caption
  - Merge transcript + caption for each time window into a combined text
  - Embed combined text, upsert with `modality="video"`, `start_sec`, `end_sec`, `transcript`, `caption`
  - Clean up temp files
- [ ] Wire into `/ingest` route for video MIME types
- [ ] Verify: upload a short `.mp4` → rows in `embeddings` with both `transcript` and `caption`

### Deliverable
Video files indexed with per-segment transcript + visual caption.

---

## Milestone 6 — Semantic Search API

**Goal:** Accept a natural language query, return ranked cross-modal results with file URLs.

### Tasks
- [ ] Write `app/routers/search.py` — `POST /search`:
  - Body: `{"query": str, "top_k": int = 5, "modality": str | None}`
  - Embed the query string
  - Call `match_embeddings` Postgres RPC (cosine similarity)
  - For each result: fetch signed URL from Storage
  - Return list of `{id, modality, score, content/transcript/caption, file_url, start_sec, end_sec}`
- [ ] Register router in `main.py`
- [ ] Add optional `modality` filter to RPC function and route
- [ ] Verify with example queries from the SPS:
  - "Find the video where a human is drinking milk" → video result
  - "Find the audio of a song by XYZ" → audio result
  - "Find this particular text" → text result

### Deliverable
`POST /search` returns ranked results across all three modalities.

---

## Milestone 7 — Web UI

**Goal:** A simple browser-based interface for uploading files and running searches — no terminal required for the demo.

### Pages / views
- **Upload tab** — drag-and-drop or file picker, shows ingestion progress and a success/error status badge per file
- **Search tab** — text input for the query, optional modality filter (All / Text / Audio / Video), displays ranked result cards

### Result card design (per modality)
- **Text** — card shows similarity score badge, a snippet of the matched chunk, filename, download link
- **Audio** — card shows score, transcript snippet, filename, timestamp range (`0:42 – 1:10`), and an inline `<audio>` player seeked to `start_sec`
- **Video** — card shows score, caption + transcript snippet, filename, timestamp range, and an inline `<video>` player seeked to `start_sec`

### Tasks
- [ ] Scaffold frontend: `cd ui && npm create vite@latest . -- --template react`, add Tailwind CSS
- [ ] Add a CORS middleware to FastAPI (`origins=["http://localhost:5173"]`) in `app/main.py`
- [ ] `ui/src/api.js` — thin wrapper around `fetch` for `POST /ingest` and `POST /search`
- [ ] `UploadZone.jsx` — drag-and-drop component, calls `/ingest`, shows per-file status (queued → processing → done / error)
- [ ] `SearchBar.jsx` — query input + modality filter dropdown, calls `/search` on submit
- [ ] `ResultCard.jsx` — renders differently based on `modality` field:
  - Text: snippet + score
  - Audio: `<audio controls>` with `#t=start_sec` appended to signed URL
  - Video: `<video controls>` with `#t=start_sec` appended to signed URL
- [ ] `App.jsx` — tab switcher (Upload / Search), compose the above components
- [ ] Add `"proxy": "http://localhost:8000"` to `vite.config.js` so `/ingest` and `/search` calls go to FastAPI
- [ ] Verify: upload one of each modality in the UI, run a query, see typed result cards with working media players

### Deliverable
`npm run dev` opens a working upload + search UI at `http://localhost:5173`.

---

## Milestone 8 — CLI Demo Interface

**Goal:** Terminal fallback for demos and scripting — useful when the UI is not running.

### Tasks
- [ ] Write `cli.py` using `typer`:
  - `python cli.py ingest <file_path>` — posts file to `/ingest`, shows progress bar
  - `python cli.py search "<query>"` — posts to `/search`, pretty-prints a `rich` table
- [ ] Add `--modality` filter flag to search command
- [ ] Add `--top-k` flag (default 5)

### Deliverable
Full demo runnable from the command line with colored output.

---

## Milestone 9 — Tests, Cleanup & Documentation

**Goal:** Repo ready for submission.

### Tasks
- [ ] Write `pytest` tests:
  - Unit: `embed()`, chunking logic, timestamp merging
  - Integration: `/health`, `/ingest` (mock storage), `/search` (mock DB)
- [ ] Add `README.md`:
  - Setup instructions (env vars, Supabase SQL, `pip install`, `npm install`)
  - How to run backend (`uvicorn`) and frontend (`npm run dev`)
  - How to ingest and search via the UI and via curl
  - Architecture summary with diagram reference
- [ ] Clean up all `TODO` comments and temp debug prints
- [ ] Ensure all secrets are in `.env` and `.env` is in `.gitignore`
- [ ] Final end-to-end smoke test: ingest one of each modality via the UI, run 3 queries, verify media players work

### Deliverable
Clean GitHub repo, passing tests, full README.

---

## File Structure (target)

```
multimodal-search/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── storage.py
│   ├── embedder.py
│   ├── pipelines/
│   │   ├── __init__.py
│   │   ├── text.py
│   │   ├── audio.py
│   │   └── video.py
│   └── routers/
│       ├── __init__.py
│       ├── ingest.py
│       └── search.py
├── ui/                          ← React + Vite frontend
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── components/
│   │   │   ├── UploadZone.jsx
│   │   │   ├── SearchBar.jsx
│   │   │   └── ResultCard.jsx
│   │   └── index.css
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
├── sql/
│   └── init.sql
├── tests/
│   ├── test_embedder.py
│   ├── test_pipelines.py
│   └── test_routes.py
├── cli.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Environment Variables

```env
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_KEY=your-service-role-key
OPENAI_API_KEY=sk-...
STORAGE_BUCKET=media
WHISPER_MODEL=base          # tiny | base | small | medium
FRAME_INTERVAL_SEC=10       # keyframe extraction interval for video
CHUNK_MAX_TOKENS=500
CHUNK_OVERLAP_TOKENS=50
CAPTION_BACKEND=blip2       # blip2 | openai_vision
CORS_ORIGINS=http://localhost:5173
```

---

## Notes

- Start with `WHISPER_MODEL=base` — fast enough for PoC, upgrade to `small` if accuracy is poor.
- BLIP-2 requires a GPU or significant RAM. For a lightweight alternative, swap in OpenAI's Vision API (`gpt-4o`) for frame captioning — add `OPENAI_VISION_MODEL=gpt-4o` to env.
- All pipelines should be `async`-friendly. For heavy CPU work (Whisper, BLIP-2), use `asyncio.to_thread()` to avoid blocking the event loop.
- The `match_embeddings` Postgres function should use `<=>` (cosine distance) not `<->` (L2) since OpenAI embeddings are normalised.
