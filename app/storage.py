from __future__ import annotations

import asyncio
from functools import lru_cache

from supabase import Client

from app.config import get_settings
from app.database import get_client


def _get_storage(client: Client, bucket: str):
    return client.storage.from_(bucket)


def _upload_sync(bucket: str, path: str, data: bytes, mime_type: str) -> str:
    client = get_client()
    storage = _get_storage(client, bucket)
    storage.upload(
        path=path,
        file=data,
        file_options={"content-type": mime_type, "upsert": "true"},
    )
    return path


def _signed_url_sync(bucket: str, path: str, expires_in: int) -> str:
    client = get_client()
    storage = _get_storage(client, bucket)
    result = storage.create_signed_url(path, expires_in)
    return result["signedURL"]


async def upload_file(bucket: str, path: str, data: bytes, mime_type: str) -> str:
    """Upload bytes to Supabase Storage and return the storage path."""
    return await asyncio.to_thread(_upload_sync, bucket, path, data, mime_type)


async def get_signed_url(bucket: str, path: str, expires_in: int = 3600) -> str:
    """Return a time-limited signed URL for a stored file."""
    return await asyncio.to_thread(_signed_url_sync, bucket, path, expires_in)
