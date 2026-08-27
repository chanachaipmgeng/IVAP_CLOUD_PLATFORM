"""Snapshot list thumbnails — ``{name}_thumb.jpg`` beside full JPEG under SNAPSHOTS_DIR."""

from __future__ import annotations

import os


def _snapshots_base() -> str:
    return os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")


def thumbnail_filename_for(snapshot_filename: str) -> str:
    if "." in snapshot_filename:
        stem, ext = snapshot_filename.rsplit(".", 1)
        return f"{stem}_thumb.{ext}"
    return f"{snapshot_filename}_thumb.jpg"


def thumbnail_disk_path_for_snapshot(snapshot_url: str | None) -> str | None:
    if not snapshot_url or not snapshot_url.startswith("/snapshots/"):
        return None
    name = snapshot_url[len("/snapshots/") :]
    return os.path.join(_snapshots_base(), thumbnail_filename_for(name))


def thumbnail_url_for_snapshot(snapshot_url: str | None) -> str | None:
    """Stable ``/snapshots/…_thumb…`` URL when the thumb exists (local) or is expected (s3).

    Worker writes thumbs via ``get_media_storage()`` alongside the full JPEG. On
    local backend we still require the file on disk; on s3 we return the stable
    path so ``resolve_media_url`` can presign (no local disk check).
    """
    if not snapshot_url or not snapshot_url.startswith("/snapshots/"):
        return None
    name = snapshot_url[len("/snapshots/") :]
    thumb_name = thumbnail_filename_for(name)
    thumb_url = f"/snapshots/{thumb_name}"
    backend = os.environ.get("MEDIA_STORAGE_BACKEND", "local").strip().lower()
    if backend == "s3":
        return thumb_url
    thumb_disk = os.path.join(_snapshots_base(), thumb_name)
    if os.path.isfile(thumb_disk):
        return thumb_url
    return None


def write_snapshot_thumbnail(snap_path: str, *, max_width: int = 320) -> str | None:
    """Resize full snapshot to a list thumbnail; return thumb disk path or None."""
    if not snap_path or not os.path.isfile(snap_path):
        return None
    try:
        import cv2
    except ImportError:
        return None

    img = cv2.imread(snap_path)
    if img is None:
        return None
    h, w = img.shape[:2]
    if w <= max_width:
        thumb = img
    else:
        scale = max_width / float(w)
        thumb = cv2.resize(img, (max_width, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)

    root, ext = os.path.splitext(snap_path)
    thumb_path = f"{root}_thumb{ext or '.jpg'}"
    if not cv2.imwrite(thumb_path, thumb, [int(cv2.IMWRITE_JPEG_QUALITY), 82]):
        return None
    return thumb_path
