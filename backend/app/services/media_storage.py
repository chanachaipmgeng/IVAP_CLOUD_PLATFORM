"""Media storage abstraction — local disk (default) or S3-compatible object store.

Today every media blob lives on a Docker volume and is served by FastAPI
``StaticFiles``. That ties the API to a single node's filesystem. This module is
the seam that lets media move to an S3-compatible store (MinIO/AWS) with
presigned GET URLs, so the API can scale horizontally — selected by
``MEDIA_STORAGE_BACKEND`` (``local`` | ``s3``).

Each media *category* (snapshots, clips, company_logos, …) maps to a local
directory (env var) and a public URL prefix. A stored object is addressed by its
``category`` + ``filename``; ``public_url`` returns either the local ``/prefix/
name`` path (local backend) or a presigned URL (s3 backend).

**DB contract:** writers always persist the *stable* path ``/prefix/filename``
(via ``save`` / ``stable_url``). Call ``resolve_media_url`` when returning URLs
to clients so S3 mode can swap in a fresh presigned GET.

Rollout: docs/media-storage-s3.md. API write sites for logos/avatars/sounds/
floor plans/camera previews go through this module; worker snapshots/clips still
write local paths until rewired separately.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.core.config import get_settings

# category -> (env var for the local dir, public URL prefix)
CATEGORIES: dict[str, tuple[str, str]] = {
    "snapshots": ("SNAPSHOTS_DIR", "/snapshots"),
    "clips": ("CLIPS_DIR", "/clips"),
    "camera_previews": ("CAMERA_PREVIEW_DIR", "/camera-previews"),
    "floor_plans": ("FLOOR_PLAN_DIR", "/floor-plans"),
    "company_logos": ("COMPANY_LOGO_DIR", "/company-logos"),
    "tenant_sounds": ("TENANT_SOUND_DIR", "/tenant-sounds"),
    "user_avatars": ("USER_AVATAR_DIR", "/user-avatars"),
}


def _category(category: str) -> tuple[str, str]:
    try:
        return CATEGORIES[category]
    except KeyError:
        raise ValueError(f"unknown media category: {category!r}") from None


def stable_url(category: str, filename: str) -> str:
    """DB-safe path ``/prefix/filename`` (never a time-limited presigned URL)."""
    _, prefix = _category(category)
    return f"{prefix}/{filename}"


def parse_stored_media_url(stored_url: str | None) -> tuple[str, str] | None:
    """Return ``(category, filename)`` for a stable ``/prefix/name`` URL."""
    if not stored_url or not stored_url.startswith("/"):
        return None
    for category, (_, prefix) in CATEGORIES.items():
        head = prefix + "/"
        if stored_url.startswith(head):
            name = stored_url[len(head) :]
            if name and "/" not in name and "\\" not in name and ".." not in name:
                return category, name
    return None


def resolve_media_url(stored_url: str | None) -> str | None:
    """Client-facing URL: relative path (local) or presigned GET (s3)."""
    if not stored_url:
        return None
    parsed = parse_stored_media_url(stored_url)
    if parsed is None:
        return stored_url
    backend = get_settings().MEDIA_STORAGE_BACKEND.strip().lower()
    if backend != "s3":
        return stored_url
    category, filename = parsed
    return get_media_storage().public_url(category, filename)


def delete_stored_media(stored_url: str | None) -> bool:
    """Delete blob for a stable stored URL; no-op when URL is unknown/missing."""
    parsed = parse_stored_media_url(stored_url)
    if parsed is None:
        return False
    category, filename = parsed
    return get_media_storage().delete(category, filename)


@dataclass
class StoredObject:
    category: str
    filename: str

    @property
    def s3_key(self) -> str:
        prefix = get_settings().MEDIA_S3_PREFIX.strip().strip("/")
        return f"{prefix}/{self.category}/{self.filename}" if prefix else f"{self.category}/{self.filename}"


class MediaStorage:
    """Write/delete a blob and resolve its public URL. Filenames are caller-chosen
    and expected to be uuid-suffixed (media is write-once, never overwritten)."""

    def save(self, category: str, filename: str, data: bytes) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    def delete(self, category: str, filename: str) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def public_url(self, category: str, filename: str) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class LocalMediaStorage(MediaStorage):
    """Current behaviour: write under the category's dir, serve at ``/prefix/name``."""

    def _dir(self, category: str) -> str:
        from app.utils.runtime_paths import resolve_writable_dir

        env_var, _ = _category(category)
        return resolve_writable_dir(env_var)

    def save(self, category: str, filename: str, data: bytes) -> str:
        path = os.path.join(self._dir(category), filename)
        with open(path, "wb") as f:
            f.write(data)
        return stable_url(category, filename)

    def delete(self, category: str, filename: str) -> bool:
        path = os.path.join(self._dir(category), filename)
        try:
            os.remove(path)
            return True
        except FileNotFoundError:
            return False

    def public_url(self, category: str, filename: str) -> str:
        return stable_url(category, filename)


class S3MediaStorage(MediaStorage):
    """S3-compatible object store (MinIO/AWS) with presigned GET URLs."""

    def __init__(self) -> None:
        self._cached_client: Any | None = None

    def _client(self):
        if self._cached_client is not None:
            return self._cached_client
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover - boto3 pinned in requirements
            raise RuntimeError("boto3 is required for the s3 media backend") from exc
        s = get_settings()
        kwargs: dict[str, str] = {}
        if s.MEDIA_S3_ENDPOINT.strip():
            kwargs["endpoint_url"] = s.MEDIA_S3_ENDPOINT.strip()
        region = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
        self._cached_client = boto3.client("s3", region_name=region, **kwargs)
        return self._cached_client

    def _bucket(self) -> str:
        bucket = get_settings().MEDIA_S3_BUCKET.strip()
        if not bucket:
            raise RuntimeError("MEDIA_S3_BUCKET is not configured")
        return bucket

    def save(self, category: str, filename: str, data: bytes) -> str:
        obj = StoredObject(category, filename)
        self._client().put_object(Bucket=self._bucket(), Key=obj.s3_key, Body=data)
        # Persist stable path in DB; clients get presigned URLs via resolve_media_url.
        return stable_url(category, filename)

    def delete(self, category: str, filename: str) -> bool:
        obj = StoredObject(category, filename)
        self._client().delete_object(Bucket=self._bucket(), Key=obj.s3_key)
        return True

    def public_url(self, category: str, filename: str) -> str:
        obj = StoredObject(category, filename)
        return self._client().generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket(), "Key": obj.s3_key},
            ExpiresIn=get_settings().MEDIA_S3_PRESIGN_TTL_SECONDS,
        )


@lru_cache
def get_media_storage() -> MediaStorage:
    backend = get_settings().MEDIA_STORAGE_BACKEND.strip().lower()
    if backend == "s3":
        return S3MediaStorage()
    if backend == "local":
        return LocalMediaStorage()
    raise ValueError(f"MEDIA_STORAGE_BACKEND must be 'local' or 's3', got {backend!r}")
