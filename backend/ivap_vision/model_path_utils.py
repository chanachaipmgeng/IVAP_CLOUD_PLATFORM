"""Shared model path normalization (YOLO weights dir, InsightFace bundle names)."""

from __future__ import annotations

import os


def models_dir() -> str:
    """Weight root. Matches ``WorkerSettings.MODELS_DIR`` (env ``MODELS_DIR``)."""
    return (
        os.environ.get("MODELS_DIR", "/app/models_store").rstrip("/")
        or "/app/models_store"
    )


def yolo_cache_dir() -> str:
    """Stable YOLO download dir. Matches ``WorkerSettings.YOLO_CACHE_DIR``."""
    return (
        os.environ.get("YOLO_CACHE_DIR", "/app/.cache/yolo").rstrip("/")
        or "/app/.cache/yolo"
    )


def resolve_model_path(model_path: str | None) -> str | None:
    """Map legacy DB paths to the worker volume (Compose: ./models -> MODELS_DIR)."""
    if model_path is None:
        return None
    raw = str(model_path).strip()
    if not raw:
        return None
    base = models_dir()
    if raw.startswith("/models/"):
        rel = raw.removeprefix("/models/").lstrip("/")
        return os.path.join(base, rel) if rel else base
    if raw.startswith("/app/models/") and not raw.startswith(f"{base}/"):
        rel = raw.removeprefix("/app/models/").lstrip("/")
        return os.path.join(base, rel) if rel else base
    return raw


def insightface_bundle_name(model_path: str | None) -> str | None:
    """
    InsightFace ``FaceAnalysis(name=...)`` expects a **bundle name** (e.g. buffalo_l), not a YOLO
    weights path. If DB/UI mistakenly stored ``/models/buffalo_l``, use the basename so the
    library still resolves models via its own cache (e.g. ~/.insightface/models/).
    """
    if model_path is None:
        return None
    raw = str(model_path).strip()
    if not raw:
        return None
    if raw.startswith("/models/") or raw.startswith("/app/models/"):
        leaf = raw.rstrip("/").split("/")[-1]
        return leaf if leaf else None
    if os.path.isabs(raw):
        leaf = os.path.basename(raw.rstrip("/"))
        return leaf if leaf else None
    return raw


def canonical_yolo_weights_path(resolved_model_path: str | None) -> str:
    """
    Map ``None`` / bare ``yolov8n.pt`` to a single absolute file under ``YOLO_CACHE_DIR`` so
    warmup and all callers share the same on-disk weight and model-cache key.
    """
    cache_dir = yolo_cache_dir()

    def _default_nano() -> str:
        os.makedirs(cache_dir, exist_ok=True)
        return os.path.join(cache_dir, "yolov8n.pt")

    if resolved_model_path is None:
        return _default_nano()
    raw = str(resolved_model_path).strip()
    if not raw:
        return _default_nano()
    # Ultralytics default name only (no directory) -> stable cache path
    if raw == "yolov8n.pt" and not os.path.dirname(raw):
        return _default_nano()
    if os.path.isabs(raw):
        p = os.path.normpath(raw)
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return p
    p = os.path.normpath(os.path.abspath(raw))
    parent = os.path.dirname(p)
    if parent:
        os.makedirs(parent, exist_ok=True)
    return p
