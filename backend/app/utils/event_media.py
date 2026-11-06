"""Resolve event snapshot/clip URLs to on-disk paths and remove files safely."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def snapshot_disk_path(snapshot_url: str | None) -> str | None:
    if not snapshot_url or not snapshot_url.startswith("/snapshots/"):
        return None
    name = snapshot_url[len("/snapshots/") :]
    if "/" in name or "\\" in name or ".." in name:
        return None
    base = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
    return os.path.join(base, name)


def clip_disk_path(clip_url: str | None) -> str | None:
    if not clip_url or not clip_url.startswith("/clips/"):
        return None
    name = clip_url[len("/clips/") :]
    if "/" in name or "\\" in name or ".." in name:
        return None
    base = os.environ.get("CLIPS_DIR", "/app/clips")
    return os.path.join(base, name)


def remove_media_file(path: str | None) -> bool:
    if not path or not os.path.isfile(path):
        return False
    try:
        os.remove(path)
        return True
    except OSError:
        logger.warning("Failed to delete media file: %s", path)
        return False
