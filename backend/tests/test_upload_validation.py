"""Upload validation — magic-byte sniffing + size caps (app/utils/upload_validation.py)."""

import io

import pytest
from starlette.datastructures import UploadFile

from app.core.exceptions import BadRequestException
from app.utils import upload_validation as uv

# Minimal valid signatures.
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 16
GIF = b"GIF89a" + b"\x00" * 16
MP3_ID3 = b"ID3\x03\x00" + b"\x00" * 32
MP3_SYNC = b"\xff\xfb\x90\x00" + b"\x00" * 32
WAV = b"RIFF\x00\x00\x00\x00WAVE" + b"\x00" * 16
OGG = b"OggS" + b"\x00" * 32
SVG = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"


def _upload(
    data: bytes, filename: str = "f", content_type: str = "application/octet-stream"
) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=io.BytesIO(data),
        headers={"content-type": content_type},
    )


# ── image ──


@pytest.mark.asyncio
@pytest.mark.parametrize("data", [PNG, JPEG, WEBP, GIF])
async def test_accepts_real_images(data):
    assert await uv.validate_image_upload(_upload(data)) == data


@pytest.mark.asyncio
async def test_rejects_svg_even_with_image_content_type():
    # A stored-XSS classic: SVG mislabeled as PNG. Magic sniffing catches it.
    with pytest.raises(BadRequestException) as ei:
        await uv.validate_image_upload(_upload(SVG, "x.png", "image/png"))
    assert "Unsupported or corrupt" in ei.value.detail


@pytest.mark.asyncio
async def test_rejects_spoofed_content_type_non_image():
    # Client claims image/png but bytes are a script.
    with pytest.raises(BadRequestException):
        await uv.validate_image_upload(
            _upload(b"#!/bin/sh\nrm -rf /", "e.png", "image/png")
        )


@pytest.mark.asyncio
async def test_image_size_cap_rejects_oversized():
    big = PNG + b"\x00" * (2 * 1024 * 1024)
    with pytest.raises(BadRequestException) as ei:
        await uv.validate_image_upload(_upload(big), max_bytes=1024 * 1024)
    assert "MB limit" in ei.value.detail


@pytest.mark.asyncio
async def test_empty_upload_rejected():
    with pytest.raises(BadRequestException) as ei:
        await uv.validate_image_upload(_upload(b""))
    assert "empty" in ei.value.detail


# ── audio ──


@pytest.mark.asyncio
@pytest.mark.parametrize("data", [MP3_ID3, MP3_SYNC, WAV, OGG])
async def test_accepts_real_audio(data):
    assert await uv.validate_audio_upload(_upload(data)) == data


@pytest.mark.asyncio
async def test_audio_rejects_an_image():
    with pytest.raises(BadRequestException):
        await uv.validate_audio_upload(_upload(PNG, "x.mp3", "audio/mpeg"))


# ── generic size-capped read ──


@pytest.mark.asyncio
async def test_read_capped_allows_under_limit_and_rejects_over():
    small = b"a" * 500
    assert await uv.read_capped(_upload(small), 1000, "File") == small

    with pytest.raises(BadRequestException) as ei:
        await uv.read_capped(_upload(b"a" * (3 * 1024 * 1024)), 1024 * 1024, "File")
    assert "MB limit" in ei.value.detail


@pytest.mark.asyncio
async def test_read_video_upload_respects_cap():
    ok = b"\x00" * 1000
    assert await uv.read_video_upload(_upload(ok), max_bytes=2000) == ok
    with pytest.raises(BadRequestException):
        await uv.read_video_upload(_upload(b"\x00" * 5000), max_bytes=2000)
