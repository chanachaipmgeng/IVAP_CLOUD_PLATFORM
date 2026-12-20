"""Worker-safe ai-core face client (detect / embed) for live CCTV and enroll."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_client: httpx.Client | None = None


def _timeout() -> float:
    try:
        from worker.config import get_worker_settings

        s = get_worker_settings()
        return float(getattr(s, "AI_CORE_FACE_TIMEOUT_SECONDS", 30.0) or 30.0)
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.core.config import get_settings

        s = get_settings()
        return float(getattr(s, "AI_CORE_FACE_TIMEOUT_SECONDS", 30.0) or 30.0)
    except Exception:  # noqa: BLE001
        pass
    try:
        return float(os.environ.get("AI_CORE_FACE_TIMEOUT_SECONDS") or 30.0)
    except ValueError:
        return 30.0


def ai_core_face_enabled() -> bool:
    from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

    return bool(resolve_ai_core_process_url("face") and ai_core_api_key())


def reset_ai_core_face_client() -> None:
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:  # noqa: BLE001
            pass
    _client = None


def _client_or_raise() -> httpx.Client:
    global _client
    from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

    url = resolve_ai_core_process_url("face")
    key = ai_core_api_key()
    if not url or not key:
        raise RuntimeError(
            "AI_CORE_FACE_URL (or AI_CORE_MGMT_URL) / AI_CORE_API_KEY not configured"
        )
    if _client is None:
        _client = httpx.Client(
            base_url=url,
            timeout=httpx.Timeout(_timeout(), connect=10.0),
            headers={"X-API-Key": key},
        )
    return _client


def face_embed(image_bytes: bytes, *, max_faces: int = 1) -> dict[str, Any] | None:
    """POST /v1/vision/face/embed. Returns JSON or None on failure."""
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
        logger.warning("ai-core face embed failed: %s", exc)
        return None


def map_embed_faces(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Map core bbox {x,y,width,height,score} to IVAP [x1,y1,x2,y2] detections."""
    out: list[dict[str, Any]] = []
    for face in (payload or {}).get("faces") or []:
        bbox = face.get("bbox") or {}
        try:
            x = float(bbox.get("x") or 0.0)
            y = float(bbox.get("y") or 0.0)
            w = float(bbox.get("width") or 0.0)
            h = float(bbox.get("height") or 0.0)
        except (TypeError, ValueError):
            continue
        det: dict[str, Any] = {
            "bbox": [x, y, x + w, y + h],
            "confidence": float(face.get("score") or bbox.get("score") or 0.0),
            "label": "face",
        }
        emb = face.get("embedding")
        if isinstance(emb, list) and len(emb) == 512:
            det["embedding"] = [float(v) for v in emb]
        out.append(det)
    return out
