"""Worker-side media persistence via ``get_media_storage()``.

Keeps DB/event payloads on stable ``/snapshots/…`` and ``/clips/…`` paths while
allowing ``MEDIA_STORAGE_BACKEND=s3`` to land blobs in object storage.
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

import cv2
import numpy as np

from app.services.media_storage import get_media_storage, stable_url
from app.utils.snapshot_thumbnails import thumbnail_filename_for
from worker.utils import write_clip

logger = logging.getLogger(__name__)


def persist_snapshot_image(filename: str, img: np.ndarray, *, jpeg_quality: int = 90) -> str:
    """Encode annotated frame + optional thumbnail; return stable ``/snapshots/…`` URL."""
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality])
    if not ok:
        raise RuntimeError(f"cv2.imencode failed for snapshot {filename}")
    storage = get_media_storage()
    url = storage.save("snapshots", filename, buf.tobytes())
    try:
        thumb_name = thumbnail_filename_for(filename)
        h, w = img.shape[:2]
        max_width = 320
        if w <= max_width:
            thumb = img
        else:
            scale = max_width / float(w)
            thumb = cv2.resize(
                img,
                (max_width, max(1, int(h * scale))),
                interpolation=cv2.INTER_AREA,
            )
        tok, tbuf = cv2.imencode(".jpg", thumb, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if tok:
            storage.save("snapshots", thumb_name, tbuf.tobytes())
    except Exception:
        logger.debug("snapshot thumbnail save failed filename=%s", filename, exc_info=True)
    return url


def persist_clip_frames(
    filename: str,
    frames: list[np.ndarray],
    fps: int,
) -> str | None:
    """Write MP4 via temp file then ``storage.save``; return stable URL or None."""
    if not frames:
        return None
    fd, tmp_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    try:
        if not write_clip(frames, tmp_path, fps):
            return None
        data = Path(tmp_path).read_bytes()
        if not data:
            return None
        return get_media_storage().save("clips", filename, data)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        try:
            os.unlink(f"{tmp_path}.part")
        except OSError:
            pass


def clip_stable_url(filename: str) -> str:
    return stable_url("clips", filename)
