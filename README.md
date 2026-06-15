# Multimodal Search

A semantic search system that ingests text, audio, and video files, generates vector embeddings for each, and lets you search across all of them with a single natural language query.

Upload a PDF transcript, a podcast episode, and a lecture recording — then ask *"where did they talk about attention mechanisms?"* and get back the exact paragraph, the audio timestamp, and the video clip, all ranked by relevance.

---

## How it works

```
File upload → Supabase Storage
          → Pipeline (per modality)
                Text  → chunk (tiktoken) → embed → store
                Audio → Groq Whisper → chunk segments → embed → store
                Video → FFmpeg extract audio + frames
                      → Groq Whisper (audio) + BLIP (frames)
                      → merge transcript + caption → embed → store

Query → embed query → pgvector cosine search → signed URLs → results
```

Embeddings are generated locally with `sentence-transformers` (`all-MiniLM-L6-v2`, 384 dimensions) — no OpenAI API key required for search. Audio and video transcription uses the Groq API (Whisper large-v3).

---

## Stack

| Layer | Tool |
|---|---|
| API | FastAPI + Uvicorn |
| Vector DB | Supabase (Postgres + pgvector) |
| File storage | Supabase Storage |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (local) |
| Transcription | Groq API — `whisper-large-v3` |
| Video processing | FFmpeg |
| Frame captioning | `Salesforce/blip-image-captioning-base` (local) |
| Frontend | React 19 + Vite + Tailwind CSS |

---

## Prerequisites

- Python 3.11
- Node.js 18+
- [FFmpeg](https://ffmpeg.org/download.html) installed and on your PATH
- A [Supabase](https://supabase.com) project
- A [Groq](https://console.groq.com) API key (free tier works)

---

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/your-username/multimodal-search.git
cd multimodal-search

py -3.11 -m venv .venv
# Windows
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_KEY=your-service-role-key        # Settings → API → service_role
GROQ_API_KEY=gsk_...
STORAGE_BUCKET=media
FRAME_INTERVAL_SEC=10                     # keyframe extraction interval (seconds)
CHUNK_MAX_TOKENS=500
CHUNK_OVERLAP_TOKENS=50
CAPTION_BACKEND=blip2                     # blip2 | openai_vision
CORS_ORIGINS=http://localhost:5173
```

### 3. Set up Supabase

**Enable pgvector** in your Supabase project: go to *Database → Extensions* and enable `vector`.

**Create a private Storage bucket** named `media`: go to *Storage → New bucket*, name it `media`, and set it to private.

**Run the schema** in *SQL Editor*:

```sql
-- paste the contents of sql/init.sql here
```

Or run it directly:

```bash
cat sql/init.sql | supabase db push  # if using the Supabase CLI
```

This creates:
- `embeddings` table with a `vector(384)` column
- HNSW index for fast cosine similarity search
- `match_embeddings` RPC function used by the search API

### 4. Start the backend

```bash
uvicorn app.main:app --reload
```

Check it's running: `GET http://localhost:8000/health` → `{"status": "ok"}`

Interactive API docs: `http://localhost:8000/docs`

### 5. Start the frontend

```bash
cd ui
npm install
npm run dev
```

Open **http://localhost:5173**

---

## Usage

### Web UI

**Upload tab** — drag and drop or click to pick files. Supported formats:

| Modality | Extensions |
|---|---|
| Text | `.txt`, `.md` |
| Audio | `.mp3`, `.wav`, `.ogg`, `.flac`, `.m4a` |
| Video | `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm` |

Files upload immediately and are processed in the background. Large video files take longer (transcription + frame captioning).

**Search tab** — type a natural language query and optionally filter by modality. Results show:
- **Text** — matched chunk with a download link
- **Audio** — transcript snippet + inline player seeked to the matched timestamp
- **Video** — caption + transcript snippet + inline player seeked to the matched timestamp

### curl / API

**Ingest a file:**

```bash
curl -X POST http://localhost:8000/ingest \
  -F "file=@/path/to/file.mp4"
```

```json
{
  "file_id": "abc-123",
  "storage_path": "video/abc-123.mp4",
  "modality": "video",
  "status": "queued"
}
```

**Search:**

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "attention mechanisms in transformers", "top_k": 5}'
```

```bash
# Filter to a single modality
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "attention mechanisms", "top_k": 5, "modality": "video"}'
```

---

## Project structure

```
multimodal-search/
├── app/
│   ├── main.py             # FastAPI app, CORS, router registration
│   ├── config.py           # Settings loaded from .env
│   ├── database.py         # Supabase client, upsert_embedding(), search_embeddings()
│   ├── storage.py          # upload_file(), get_signed_url()
│   ├── embedder.py         # embed(text) → list[float] via sentence-transformers
│   ├── transcriber.py      # transcribe(audio_path) → segments via Groq Whisper
│   └── pipelines/
│       ├── text.py         # Chunk → embed → store
│       ├── audio.py        # Transcribe → chunk segments → embed → store
│       └── video.py        # FFmpeg + Whisper + BLIP → embed → store
│   └── routers/
│       ├── ingest.py       # POST /ingest
│       └── search.py       # POST /search
├── ui/                     # React + Vite frontend
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       └── components/
│           ├── UploadZone.jsx
│           ├── SearchBar.jsx
│           └── ResultCard.jsx
├── sql/
│   └── init.sql            # pgvector schema + RPC function
├── tests/
├── requirements.txt
└── .env.example
```

---

## Environment variables reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `SUPABASE_URL` | Yes | — | Your Supabase project URL |
| `SUPABASE_KEY` | Yes | — | Service role key (not the anon key) |
| `GROQ_API_KEY` | Yes | — | Groq API key for Whisper transcription |
| `STORAGE_BUCKET` | No | `media` | Supabase Storage bucket name |
| `FRAME_INTERVAL_SEC` | No | `10` | Seconds between keyframe extractions for video |
| `CHUNK_MAX_TOKENS` | No | `500` | Max tokens per text chunk |
| `CHUNK_OVERLAP_TOKENS` | No | `50` | Overlap between consecutive chunks |
| `CAPTION_BACKEND` | No | `blip2` | Frame captioning model: `blip2` or `openai_vision` |
| `CORS_ORIGINS` | No | `http://localhost:5173` | Comma-separated allowed origins |

---

## Notes

- **First video upload** triggers a ~900 MB model download for BLIP (`Salesforce/blip-image-captioning-base`). Subsequent uploads load from cache.
- **No GPU required** — everything runs on CPU. Video processing is slower without a GPU.
- **Groq free tier** has a generous daily limit for Whisper transcription, sufficient for development and demos.
- The `SUPABASE_KEY` must be the **service role** key (not the anon key) to allow server-side storage uploads and bypassing row-level security.

---

## License

MIT
