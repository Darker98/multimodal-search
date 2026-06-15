from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:
    supabase_url: str
    supabase_key: str
    groq_api_key: str
    storage_bucket: str
    whisper_model: str
    frame_interval_sec: int
    chunk_max_tokens: int
    chunk_overlap_tokens: int
    caption_backend: str
    cors_origins: list[str]

    def __init__(self) -> None:
        self.supabase_url = self._require("SUPABASE_URL")
        self.supabase_key = self._require("SUPABASE_KEY")
        self.groq_api_key = self._require("GROQ_API_KEY")
        self.storage_bucket = os.getenv("STORAGE_BUCKET", "media")
        self.whisper_model = os.getenv("WHISPER_MODEL", "base")
        self.frame_interval_sec = int(os.getenv("FRAME_INTERVAL_SEC", "10"))
        self.chunk_max_tokens = int(os.getenv("CHUNK_MAX_TOKENS", "500"))
        self.chunk_overlap_tokens = int(os.getenv("CHUNK_OVERLAP_TOKENS", "50"))
        self.caption_backend = os.getenv("CAPTION_BACKEND", "blip2")
        raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
        self.cors_origins = [o.strip() for o in raw_origins.split(",")]

    @staticmethod
    def _require(key: str) -> str:
        value = os.getenv(key)
        if not value:
            raise RuntimeError(f"Required environment variable '{key}' is not set.")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
