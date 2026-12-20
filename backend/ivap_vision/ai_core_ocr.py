"""Call core RapidOCR through the management BFF.

Returns recognized page text. Missing config, a down core, or an empty read
returns no text. This module never invents characters.
"""

from __future__ import annotations

import base64
import logging
import os
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def _mgmt_url() -> str:
    try:
        from worker.config import get_worker_settings

        value = (get_worker_settings().AI_CORE_MGMT_URL or "").strip()
        if value:
            return value.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.core.config import get_settings

        value = (get_settings().AI_CORE_MGMT_URL or "").strip()
        if value:
            return value.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    return (os.environ.get("AI_CORE_MGMT_URL") or "").strip().rstrip("/")


def _api_key() -> str:
    from ivap_vision.ai_core_urls import ai_core_api_key

    return ai_core_api_key()


def ocr_configured() -> bool:
    return bool(_mgmt_url() and _api_key())


def _jpeg_base64(frame: np.ndarray) -> str | None:
    try:
        import cv2
    except Exception:  # noqa: BLE001
        return None
    ok, encoded = cv2.imencode(".jpg", frame)
    if not ok:
        return None
    return base64.b64encode(encoded.tobytes()).decode("ascii")


def recognize_frame(frame: np.ndarray, *, timeout: float = 15.0) -> str:
    """POST one JPEG frame to ``/v1/core/ocr``. Empty string when unavailable."""
    if frame is None or getattr(frame, "size", 0) == 0 or not ocr_configured():
        return ""
    payload_b64 = _jpeg_base64(frame)
    if not payload_b64:
        return ""
    try:
        import httpx
    except Exception:  # noqa: BLE001
        return ""
    url = f"{_mgmt_url()}/v1/core/ocr"
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
            response = client.post(
                url,
                headers={"X-API-Key": _api_key()},
                json={
                    "base64": payload_b64,
                    "media_type": "image/jpeg",
                    "filename": "frame.jpg",
                },
            )
        if response.status_code >= 400:
            logger.info("core OCR returned %s", response.status_code)
            return ""
        body: dict[str, Any] = response.json() if response.content else {}
    except Exception as exc:  # noqa: BLE001
        logger.info("core OCR unavailable: %s", exc)
        return ""
    pages = body.get("pages")
    if not isinstance(pages, list):
        return ""
    chunks: list[str] = []
    for page in pages:
        if isinstance(page, dict):
            text = str(page.get("text") or "").strip()
            if text:
                chunks.append(text)
    return "\n".join(chunks).strip()
