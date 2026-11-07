"""Pipeline event media → ``MEDIA_STORAGE_BACKEND`` (local default, s3 optional)."""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

from app.services.worker_media import persist_snapshot_image, save_clip_bytes

logger = logging.getLogger(__name__)


def persist_event_snapshot(annotated, filename: str) -> str | None:
    """Write snapshot (+ thumb) via media storage; return stable ``/snapshots/...`` URL."""
    return persist_snapshot_image(annotated, filename)


def persist_event_clip(frames: list, filename: str, *, fps: int = 10) -> str | None:
    """Render MP4 to a temp file, upload via media storage, return stable clip URL."""
    if not frames:
        return None
    from worker.utils import write_clip

    tmp_dir = tempfile.mkdtemp(prefix="ivap_clip_")
    tmp_path = os.path.join(tmp_dir, filename)
    try:
        ok = write_clip(frames, tmp_path, fps)
        if not ok or not os.path.isfile(tmp_path):
            logger.warning(
                "persist_event_clip: write_clip failed filename=%s frames=%d",
                filename,
                len(frames),
            )
            return None
        data = Path(tmp_path).read_bytes()
        if not data:
            return None
        return save_clip_bytes(filename, data)
    finally:
        try:
            if os.path.isfile(tmp_path):
                os.unlink(tmp_path)
            os.rmdir(tmp_dir)
        except OSError:
            pass
