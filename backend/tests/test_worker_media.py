"""Worker media helpers — local + mocked S3 (no live MinIO)."""

from unittest.mock import MagicMock

import numpy as np
import pytest

from app.services.media_storage import S3MediaStorage, get_media_storage
from app.services.worker_media import (
    encode_jpeg,
    expected_stable_url,
    persist_snapshot_image,
    save_clip_bytes,
    save_snapshot_bytes,
)


@pytest.fixture
def tiny_bgr():
    # 8x8 solid blue
    img = np.zeros((8, 8, 3), dtype=np.uint8)
    img[:, :] = (255, 0, 0)
    return img


def test_encode_jpeg_roundtrip(tiny_bgr):
    data = encode_jpeg(tiny_bgr, quality=80)
    assert data is not None
    assert data[:2] == b"\xff\xd8"  # JPEG SOI


def test_save_snapshot_local(monkeypatch, tmp_path, tiny_bgr):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    get_media_storage.cache_clear()
    monkeypatch.setattr(
        __import__("app.core.config", fromlist=["get_settings"]).get_settings(),
        "MEDIA_STORAGE_BACKEND",
        "local",
        raising=False,
    )
    get_media_storage.cache_clear()

    url = persist_snapshot_image(tiny_bgr, "evt_abc.jpg")
    assert url == "/snapshots/evt_abc.jpg"
    assert (tmp_path / "evt_abc.jpg").is_file()
    assert (tmp_path / "evt_abc_thumb.jpg").is_file()
    get_media_storage.cache_clear()


def test_save_clip_bytes_s3(monkeypatch):
    from app.core.config import get_settings

    get_media_storage.cache_clear()
    s = get_settings()
    monkeypatch.setattr(s, "MEDIA_STORAGE_BACKEND", "s3", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_BUCKET", "ivap-media", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_PREFIX", "media", raising=False)
    get_media_storage.cache_clear()

    client = MagicMock()
    monkeypatch.setattr(S3MediaStorage, "_client", lambda self: client)

    url = save_clip_bytes("pipe_1.mp4", b"ftypisom-fake")
    assert url == expected_stable_url("clips", "pipe_1.mp4")
    client.put_object.assert_called_once()
    kwargs = client.put_object.call_args.kwargs
    assert kwargs["Bucket"] == "ivap-media"
    assert kwargs["Key"].endswith("clips/pipe_1.mp4")
    assert kwargs["Body"] == b"ftypisom-fake"
    get_media_storage.cache_clear()


def test_save_snapshot_bytes_s3(monkeypatch):
    from app.core.config import get_settings

    get_media_storage.cache_clear()
    s = get_settings()
    monkeypatch.setattr(s, "MEDIA_STORAGE_BACKEND", "s3", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_BUCKET", "ivap-media", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_PREFIX", "media", raising=False)
    get_media_storage.cache_clear()

    client = MagicMock()
    monkeypatch.setattr(S3MediaStorage, "_client", lambda self: client)

    url = save_snapshot_bytes("snap.jpg", b"JPEGDATA")
    assert url == "/snapshots/snap.jpg"
    client.put_object.assert_called_once()
    get_media_storage.cache_clear()
