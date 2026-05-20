"""Writable media directory resolution (CI / local dev without /app)."""

import os

from app.utils.runtime_paths import resolve_writable_dir


def test_resolve_writable_dir_uses_explicit_env(monkeypatch, tmp_path):
    target = tmp_path / "camera_streams"
    monkeypatch.setenv("CAMERA_STREAMS_DIR", str(target))
    assert resolve_writable_dir("CAMERA_STREAMS_DIR") == str(target)
    assert target.is_dir()
