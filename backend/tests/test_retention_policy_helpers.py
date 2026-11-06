"""Retention path parsers + orphan purge helpers (tmp_path, no DB)."""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.services import retention_policy as rp


def test_media_filename_parsers():
    assert rp._floor_plan_filename(None) is None
    assert rp._floor_plan_filename("/other/x.png") is None
    assert rp._floor_plan_filename("/floor-plans/ok.png") == "ok.png"
    assert rp._floor_plan_filename("/floor-plans/a/../b.png") is None
    assert rp._floor_plan_filename("/floor-plans/sub/a.png") is None

    assert rp._camera_preview_filename("/camera-previews/p.jpg") == "p.jpg"
    assert rp._camera_preview_filename("/camera-previews/../x.jpg") is None
    assert rp._camera_preview_filename(None) is None

    assert rp._export_rel_path("/exports/co/job.zip") == "co/job.zip"
    assert rp._export_rel_path("/exports/../evil") is None
    assert rp._export_rel_path(None) is None


def test_camera_stream_rel_path():
    base = "/data/streams"
    assert (
        rp._camera_stream_rel_path("/data/streams/co/file.mp4", base) == "co/file.mp4"
    )
    assert rp._camera_stream_rel_path("/elsewhere/x.mp4", base) is None
    assert rp._camera_stream_rel_path(None, base) is None


def test_purge_orphan_dir_and_streams(tmp_path: Path):
    cutoff = datetime.now(UTC) - timedelta(days=1)
    old = tmp_path / "old.jpg"
    new = tmp_path / "new.jpg"
    keep = tmp_path / "keep.jpg"
    old.write_bytes(b"1")
    new.write_bytes(b"2")
    keep.write_bytes(b"3")
    old_ts = time.time() - 10 * 86400
    os.utime(old, (old_ts, old_ts))
    os.utime(keep, (old_ts, old_ts))

    deleted = rp._purge_orphan_dir(
        str(tmp_path), referenced={"keep.jpg"}, cutoff=cutoff
    )
    assert deleted == 1
    assert not old.exists()
    assert keep.exists()
    assert new.exists()
    assert rp._purge_orphan_dir(str(tmp_path / "missing"), set(), cutoff) == 0

    streams = tmp_path / "streams"
    co = streams / "company-a"
    co.mkdir(parents=True)
    orphan = co / "clip.mp4"
    orphan.write_bytes(b"x")
    os.utime(orphan, (old_ts, old_ts))
    kept = co / "kept.mp4"
    kept.write_bytes(b"y")
    os.utime(kept, (old_ts, old_ts))
    n = rp._purge_orphan_camera_streams(
        str(streams),
        referenced={"company-a/kept.mp4"},
        cutoff=cutoff,
    )
    assert n == 1
    assert not orphan.exists()
    assert kept.exists()
    assert rp._purge_orphan_camera_streams(str(tmp_path / "nope"), set(), cutoff) == 0
