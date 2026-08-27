"""Worker media persistence via get_media_storage (local + s3)."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np
import pytest


def test_persist_snapshot_image_local(monkeypatch, tmp_path):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    monkeypatch.setenv("MEDIA_STORAGE_BACKEND", "local")
    from app.services.media_storage import get_media_storage
    from worker.worker_media import persist_snapshot_image

    get_media_storage.cache_clear()
    img = np.zeros((40, 80, 3), dtype=np.uint8)
    url = persist_snapshot_image("pipe_abcd1234.jpg", img)
    assert url == "/snapshots/pipe_abcd1234.jpg"
    assert (tmp_path / "pipe_abcd1234.jpg").is_file()
    assert (tmp_path / "pipe_abcd1234_thumb.jpg").is_file()
    get_media_storage.cache_clear()


def test_persist_snapshot_image_s3(monkeypatch):
    from app.core.config import get_settings
    from app.services.media_storage import S3MediaStorage, get_media_storage
    from worker.worker_media import persist_snapshot_image

    s = get_settings()
    monkeypatch.setattr(s, "MEDIA_STORAGE_BACKEND", "s3", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_BUCKET", "ivap-media", raising=False)
    get_media_storage.cache_clear()

    client = MagicMock()
    monkeypatch.setattr(S3MediaStorage, "_client", lambda self: client)

    img = np.zeros((40, 80, 3), dtype=np.uint8)
    url = persist_snapshot_image("evt_s3.jpg", img)
    assert url == "/snapshots/evt_s3.jpg"
    # full + thumb
    assert client.put_object.call_count >= 2
    get_media_storage.cache_clear()


def test_clip_stable_url():
    from worker.worker_media import clip_stable_url

    assert clip_stable_url("a.mp4") == "/clips/a.mp4"


def test_thumbnail_url_s3_without_local_file(monkeypatch, tmp_path):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    monkeypatch.setenv("MEDIA_STORAGE_BACKEND", "s3")
    from app.utils.snapshot_thumbnails import thumbnail_url_for_snapshot

    assert (
        thumbnail_url_for_snapshot("/snapshots/x.jpg") == "/snapshots/x_thumb.jpg"
    )


def test_thumbnail_url_local_requires_file(monkeypatch, tmp_path):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    monkeypatch.setenv("MEDIA_STORAGE_BACKEND", "local")
    from app.utils.snapshot_thumbnails import thumbnail_url_for_snapshot

    assert thumbnail_url_for_snapshot("/snapshots/missing.jpg") is None
    (tmp_path / "ok_thumb.jpg").write_bytes(b"x")
    assert thumbnail_url_for_snapshot("/snapshots/ok.jpg") == "/snapshots/ok_thumb.jpg"
