"""Upload validation — magic-byte (content sniffing) + size caps.

Most upload endpoints did ``await file.read()`` with no size limit, so a request
under nginx's large ``client_max_body_size`` (needed for model/video uploads)
could pull gigabytes straight into memory. And type checks, where they existed,
trusted the client-supplied ``Content-Type`` — spoofable, and no defence against
a polyglot or an SVG (a stored-XSS vector once served back from the media mount).

This validates the actual file **signature** (first bytes) against an allowlist
and enforces a per-category byte cap while reading in chunks, so an oversized
upload is rejected without being fully buffered first. No third-party dependency
— the signatures are checked directly.

SVG and other text formats have no raster/audio magic, so they are rejected by
construction (never added to an allowlist).
"""

from __future__ import annotations

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import BadRequestException

_CHUNK = 64 * 1024


# ── signature sniffing ──


def _sniff_image(head: bytes) -> str | None:
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def _sniff_audio(head: bytes) -> str | None:
    if head[:3] == b"ID3":
        return "mp3"
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        return "mp3"  # MPEG audio frame sync (MP3 without ID3 tag)
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"OggS":
        return "ogg"
    if head[4:8] == b"ftyp":
        return "m4a"  # ISO-BMFF (m4a/mp4 audio container)
    return None


# ── size-capped read ──


async def read_capped(file: UploadFile, max_bytes: int, label: str) -> bytes:
    """Read the upload, rejecting once it exceeds ``max_bytes`` (chunked, so an
    oversized file is refused before the whole thing is in memory)."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise BadRequestException(
                detail=f"{label} exceeds the {max_bytes // (1024 * 1024)} MB limit"
            )
        chunks.append(chunk)
    if total == 0:
        raise BadRequestException(detail=f"{label} is empty")
    return b"".join(chunks)


async def _validate(
    file: UploadFile, *, max_bytes: int, sniff, allowed_desc: str
) -> bytes:
    data = await read_capped(file, max_bytes, "File")
    if sniff(data[:16]) is None:
        raise BadRequestException(
            detail=f"Unsupported or corrupt file. Allowed: {allowed_desc}"
        )
    return data


# ── public API ──


async def validate_image_upload(
    file: UploadFile, *, max_bytes: int | None = None
) -> bytes:
    """Return the bytes of a genuine JPEG/PNG/WebP/GIF (SVG and spoofed types rejected)."""
    cap = max_bytes or get_settings().MAX_UPLOAD_IMAGE_MB * 1024 * 1024
    return await _validate(
        file, max_bytes=cap, sniff=_sniff_image, allowed_desc="JPEG, PNG, WebP, GIF"
    )


async def validate_audio_upload(
    file: UploadFile, *, max_bytes: int | None = None
) -> bytes:
    """Return the bytes of a genuine MP3/WAV/OGG/M4A."""
    cap = max_bytes or get_settings().MAX_UPLOAD_AUDIO_MB * 1024 * 1024
    return await _validate(
        file, max_bytes=cap, sniff=_sniff_audio, allowed_desc="MP3, WAV, OGG, M4A"
    )


async def read_video_upload(file: UploadFile, *, max_bytes: int | None = None) -> bytes:
    """Size-capped read for large video uploads (container formats vary; the
    worker validates decodability downstream, so only the cap is enforced here)."""
    cap = max_bytes or get_settings().MAX_UPLOAD_VIDEO_MB * 1024 * 1024
    return await read_capped(file, cap, "Video")
