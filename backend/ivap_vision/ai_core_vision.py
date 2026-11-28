"""Optional cutover to ai-core-service vision-inference (YOLO detect on :8090).

Importable from worker / ivap_vision without requiring the FastAPI app package.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_client: httpx.Client | None = None


def _cfg() -> tuple[str, str, float]:
    """Resolve URL / key / timeout from worker settings, app settings, or env."""
    url = key = ""
    timeout = 30.0
    try:
        from worker.config import get_worker_settings

        s = get_worker_settings()
        url = (getattr(s, "AI_CORE_VISION_URL", "") or "").strip()
        key = (getattr(s, "AI_CORE_API_KEY", "") or "").strip()
        timeout = float(getattr(s, "AI_CORE_VISION_TIMEOUT_SECONDS", 30.0) or 30.0)
        if url and key:
            return url.rstrip("/"), key, timeout
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.core.config import get_settings

        s = get_settings()
        url = (getattr(s, "AI_CORE_VISION_URL", "") or "").strip()
        key = (getattr(s, "AI_CORE_API_KEY", "") or "").strip()
        timeout = float(getattr(s, "AI_CORE_VISION_TIMEOUT_SECONDS", 30.0) or 30.0)
        if url and key:
            return url.rstrip("/"), key, timeout
    except Exception:  # noqa: BLE001
        pass
    url = (os.environ.get("AI_CORE_VISION_URL") or "").strip().rstrip("/")
    key = (os.environ.get("AI_CORE_API_KEY") or "").strip()
    try:
        timeout = float(os.environ.get("AI_CORE_VISION_TIMEOUT_SECONDS") or 30.0)
    except ValueError:
        timeout = 30.0
    return url, key, timeout


def ai_core_vision_enabled() -> bool:
    url, key, _ = _cfg()
    return bool(url and key)


def reset_ai_core_vision_client() -> None:
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:  # noqa: BLE001
            pass
    _client = None


def _client_or_raise() -> httpx.Client:
    global _client
    url, key, timeout = _cfg()
    if not url or not key:
        raise RuntimeError("AI_CORE_VISION_URL / AI_CORE_API_KEY not configured")
    if _client is None:
        _client = httpx.Client(
            base_url=url,
            timeout=httpx.Timeout(timeout, connect=10.0),
            headers={"X-API-Key": key},
        )
    return _client


def _map_detections(raw: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for det in raw or []:
        bbox = det.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            continue
        item: dict[str, Any] = {
            "bbox": [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])],
            "confidence": float(det.get("confidence") or 0.0),
            "label": str(det.get("label") or ""),
            "class_id": int(det.get("classId", det.get("class_id", 0)) or 0),
        }
        track_id = det.get("trackId", det.get("track_id"))
        if track_id is not None:
            item["track_id"] = int(track_id)
        out.append(item)
    return out


def vision_detect(
    image_bytes: bytes,
    *,
    model_id: str | None = None,
    confidence: float | None = None,
    iou: float | None = None,
    imgsz: int | None = None,
    classes: str | None = None,
) -> dict[str, Any] | None:
    """POST /v1/vision/detect. Returns JSON or None on failure."""
    if not ai_core_vision_enabled():
        return None
    try:
        client = _client_or_raise()
        data: dict[str, str] = {}
        if model_id:
            data["modelId"] = model_id
        if confidence is not None:
            data["confidence"] = str(confidence)
        if iou is not None:
            data["iou"] = str(iou)
        if imgsz is not None:
            data["imgsz"] = str(imgsz)
        if classes:
            data["classes"] = classes
        resp = client.post(
            "/v1/vision/detect",
            data=data or None,
            files={"file": ("frame.jpg", image_bytes, "image/jpeg")},
        )
        resp.raise_for_status()
        payload = resp.json()
        return {
            "width": int(payload.get("width") or 0),
            "height": int(payload.get("height") or 0),
            "modelId": str(payload.get("modelId") or model_id or ""),
            "detections": _map_detections(payload.get("detections")),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core vision detect failed; falling back to local: %s", exc)
        return None


def vision_detect_batch(
    images: list[bytes],
    *,
    model_id: str | None = None,
    confidence: float | None = None,
    iou: float | None = None,
    imgsz: int | None = None,
    classes: str | None = None,
) -> list[list[dict[str, Any]]] | None:
    """POST /v1/vision/detect/batch. Returns list of detection lists or None."""
    if not ai_core_vision_enabled():
        return None
    if not images:
        return []
    try:
        client = _client_or_raise()
        data: dict[str, str] = {}
        if model_id:
            data["modelId"] = model_id
        if confidence is not None:
            data["confidence"] = str(confidence)
        if iou is not None:
            data["iou"] = str(iou)
        if imgsz is not None:
            data["imgsz"] = str(imgsz)
        if classes:
            data["classes"] = classes
        files = [("files", (f"f{i}.jpg", img, "image/jpeg")) for i, img in enumerate(images)]
        resp = client.post("/v1/vision/detect/batch", data=data or None, files=files)
        resp.raise_for_status()
        payload = resp.json()
        results = payload.get("results") or []
        return [_map_detections(r.get("detections")) for r in results]
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core vision detect/batch failed; falling back to local: %s", exc)
        return None


def model_id_from_path(model_path: str | None) -> str:
    if not model_path:
        return "yolov8n"
    return Path(model_path).stem or "yolov8n"
