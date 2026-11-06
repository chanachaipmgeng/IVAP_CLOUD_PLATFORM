"""Snapshot thumbnail naming helpers."""

from __future__ import annotations

from pathlib import Path

from app.utils import snapshot_thumbnails as st


def test_thumbnail_naming_and_url(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    assert st.thumbnail_filename_for("a.jpg") == "a_thumb.jpg"
    assert st.thumbnail_filename_for("noext") == "noext_thumb.jpg"
    assert st.thumbnail_disk_path_for_snapshot(None) is None
    assert st.thumbnail_disk_path_for_snapshot("/other/x.jpg") is None
    path = st.thumbnail_disk_path_for_snapshot("/snapshots/a.jpg")
    assert path and path.endswith("a_thumb.jpg")

    assert st.thumbnail_url_for_snapshot("/snapshots/a.jpg") is None
    (tmp_path / "a_thumb.jpg").write_bytes(b"x")
    assert st.thumbnail_url_for_snapshot("/snapshots/a.jpg") == "/snapshots/a_thumb.jpg"
    assert st.write_snapshot_thumbnail(str(tmp_path / "missing.jpg")) is None
