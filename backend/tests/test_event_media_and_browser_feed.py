"""event_media + browser_feed pure helpers."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from app.utils import browser_feed, event_media


def test_event_media_paths_and_remove(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path / "snap"))
    monkeypatch.setenv("CLIPS_DIR", str(tmp_path / "clips"))
    (tmp_path / "snap").mkdir()
    (tmp_path / "clips").mkdir()

    assert event_media.snapshot_disk_path(None) is None
    assert event_media.snapshot_disk_path("/other/x.jpg") is None
    assert event_media.snapshot_disk_path("/snapshots/../x.jpg") is None
    snap = event_media.snapshot_disk_path("/snapshots/a.jpg")
    assert snap and snap.endswith("a.jpg")

    assert event_media.clip_disk_path("/clips/c.mp4")
    assert event_media.clip_disk_path("/clips/a/b.mp4") is None

    f = tmp_path / "snap" / "a.jpg"
    f.write_bytes(b"x")
    assert event_media.remove_media_file(str(f)) is True
    assert event_media.remove_media_file(str(f)) is False
    assert event_media.remove_media_file(None) is False


def test_browser_feed_helpers():
    fid = uuid4()
    url = browser_feed.format_browser_stream_url(fid)
    assert url.startswith("browser://")
    assert browser_feed.parse_browser_feed_id(url) == str(fid)
    assert browser_feed.parse_browser_feed_id("rtsp://x") is None
    assert browser_feed.parse_browser_feed_id("") is None
    assert browser_feed.is_browser_protocol("Browser") is True
    assert browser_feed.is_browser_protocol("rtsp") is False
