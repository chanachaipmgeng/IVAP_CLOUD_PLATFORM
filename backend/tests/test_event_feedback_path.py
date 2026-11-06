"""event_feedback snapshot path helper."""

from __future__ import annotations

from pathlib import Path

from app.services.event_feedback_service import _snapshot_disk_path


def test_snapshot_disk_path(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    assert _snapshot_disk_path(None) is None
    assert _snapshot_disk_path("/clips/x.jpg") is None
    assert _snapshot_disk_path("/snapshots/a/b.jpg") is None
    p = _snapshot_disk_path("/snapshots/ok.jpg")
    assert p == str(tmp_path / "ok.jpg")
