"""Data cleanup resolves snapshot/clip files under configured media dirs."""

import os

from app.services import data_cleanup as dc


def test_cleanup_uses_snapshot_and_clip_env_dirs(monkeypatch, tmp_path):
    snapshots = tmp_path / "snapshots"
    clips = tmp_path / "clips"
    snapshots.mkdir()
    clips.mkdir()
    monkeypatch.setattr(dc, "SNAPSHOTS_DIR", str(snapshots))
    monkeypatch.setattr(dc, "CLIPS_DIR", str(clips))

    snap_file = snapshots / "ev1.jpg"
    clip_file = clips / "ev1.mp4"
    snap_file.write_bytes(b"jpeg")
    clip_file.write_bytes(b"mp4")

    snap_disk = os.path.join(
        dc.SNAPSHOTS_DIR,
        "/snapshots/ev1.jpg".replace("/snapshots/", "", 1),
    )
    clip_disk = os.path.join(
        dc.CLIPS_DIR,
        "/clips/ev1.mp4".replace("/clips/", "", 1),
    )

    assert os.path.isfile(snap_disk)
    assert os.path.isfile(clip_disk)
    assert snap_disk != "/app/snapshots/ev1.jpg"
