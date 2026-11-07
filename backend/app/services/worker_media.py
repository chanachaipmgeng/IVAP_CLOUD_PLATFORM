"""Shared helpers for persisting event media through ``MediaStorage``.

Used by the AI worker (snapshots/clips) and unit-tested with a fake S3 client.
Local filesystem remains the default (``MEDIA_STORAGE_BACKEND=local``).
"""

from __future__ import annotations

import logging

from app.services.media_storage import get_media_storage, stable_url
from app.utils.snapshot_thumbnails import thumbnail_filename_for

logger = logging.getLogger(__name__)


def encode_jpeg(image, *, quality: int = 90) -> bytes | None:
    """Encode a BGR ndarray to JPEG bytes. Returns ``None`` on failure."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover - worker image always has cv2
        return None
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return None
    ok, buf = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        return None
    return buf.tobytes()


def encode_jpeg_thumbnail(
    image, *, max_width: int = 320, quality: int = 82
) -> bytes | None:
    """Resize then JPEG-encode for list thumbnails."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover
        return None
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return None
    h, w = image.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        image = cv2.resize(
            image,
            (max_width, max(1, int(h * scale))),
            interpolation=cv2.INTER_AREA,
        )
    return encode_jpeg(image, quality=quality)


def save_snapshot_bytes(filename: str, jpeg_bytes: bytes) -> str:
    """Persist a snapshot JPEG; returns the stable ``/snapshots/<name>`` URL."""
    return get_media_storage().save("snapshots", filename, jpeg_bytes)


def save_clip_bytes(filename: str, mp4_bytes: bytes) -> str:
    """Persist a clip MP4; returns the stable ``/clips/<name>`` URL."""
    return get_media_storage().save("clips", filename, mp4_bytes)


def persist_snapshot_image(
    image, filename: str, *, jpeg_quality: int = 90
) -> str | None:
    """Encode + save full JPEG and sibling thumb; return stable snapshot URL."""
    data = encode_jpeg(image, quality=jpeg_quality)
    if not data:
        logger.warning("persist_snapshot_image: JPEG encode failed for %s", filename)
        return None
    url = save_snapshot_bytes(filename, data)
    thumb_name = thumbnail_filename_for(filename)
    thumb_bytes = encode_jpeg_thumbnail(image)
    if thumb_bytes:
        try:
            save_snapshot_bytes(thumb_name, thumb_bytes)
        except Exception:
            logger.exception(
                "persist_snapshot_image: thumb save failed for %s", thumb_name
            )
    return url


def expected_stable_url(category: str, filename: str) -> str:
    """Pure helper for tests — does not touch storage."""
    return stable_url(category, filename)
