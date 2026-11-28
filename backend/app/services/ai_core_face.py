"""Optional cutover to ai-core-service face-inference (detect / embed / quality)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

logger = logging.getLogger(__name__)

_client: httpx.Client | None = None


def ai_core_face_enabled() -> bool:
    return bool(resolve_ai_core_process_url("face") and ai_core_api_key())


def reset_ai_core_face_client() -> None:
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:  # noqa: BLE001
            pass
    _client = None
    get_settings.cache_clear()


def _client_or_raise() -> httpx.Client:
    global _client
    settings = get_settings()
    url = resolve_ai_core_process_url("face")
    key = ai_core_api_key()
    if not url or not key:
        raise RuntimeError(
            "AI_CORE_FACE_URL (or AI_CORE_MGMT_URL) / AI_CORE_API_KEY not configured"
        )
    if _client is None:
        timeout = float(settings.AI_CORE_FACE_TIMEOUT_SECONDS or 30.0)
        _client = httpx.Client(
            base_url=url,
            timeout=httpx.Timeout(timeout, connect=10.0),
            headers={"X-API-Key": key},
        )
    return _client


def face_embed(image_bytes: bytes, *, max_faces: int = 1) -> dict[str, Any] | None:
    """POST /v1/vision/face/embed. Returns JSON or None on transport/HTTP failure."""
    if not ai_core_face_enabled():
        return None
    try:
        client = _client_or_raise()
        resp = client.post(
            "/v1/vision/face/embed",
            data={"maxFaces": str(max(1, int(max_faces))), "preCropped": "false"},
            files={"file": ("frame.jpg", image_bytes, "image/jpeg")},
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core face embed failed; falling back to local: %s", exc)
        return None


def face_detect(image_bytes: bytes) -> dict[str, Any] | None:
    if not ai_core_face_enabled():
        return None
    try:
        client = _client_or_raise()
        resp = client.post(
            "/v1/vision/face/detect",
            files={"file": ("frame.jpg", image_bytes, "image/jpeg")},
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core face detect failed; falling back to local: %s", exc)
        return None


def face_quality(image_bytes: bytes) -> dict[str, Any] | None:
    if not ai_core_face_enabled():
        return None
    try:
        client = _client_or_raise()
        resp = client.post(
            "/v1/vision/face/quality",
            files={"file": ("frame.jpg", image_bytes, "image/jpeg")},
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core face quality failed; falling back to local: %s", exc)
        return None
