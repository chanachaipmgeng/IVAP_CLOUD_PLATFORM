"""
Refcounted cache for heavy ML models (YOLO, InsightFace) shared across pipelines,
playground, and face enroll. InsightFace inference is serialized per cached instance
so the thread-pool enroll path can safely share the same FaceAnalysis instance as pipelines.
Optional warmup holds one ref until worker shutdown.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from ivap_vision.model_path_utils import canonical_yolo_weights_path
from ivap_vision.models.face_recognizer import FaceRecognizer
from ivap_vision.models.yolo_detector import YOLODetector
from ivap_vision.torch_device import effective_yolo_device

logger = logging.getLogger(__name__)

_lock = threading.RLock()


class ModelWarmupSettings(Protocol):
    """Duck type for ``worker.config.WorkerSettings`` warmup fields."""

    WORKER_MODEL_WARMUP: str
    WORKER_DEVICE: str


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class _RefEntry:
    model: Any
    ref: int


class ThreadSafeFaceWrapper:
    """Delegates to FaceRecognizer; serializes predict/get_embedding per instance.

    InsightFace / ONNX is not safe for concurrent get() on the same FaceAnalysis.
    Lock is per wrapper so distinct cache keys (device/bundle/det_size) do not
    serialize against each other.
    """

    __slots__ = ("_infer_lock", "_inner")

    def __init__(self, inner: FaceRecognizer) -> None:
        self._inner = inner
        self._infer_lock = threading.Lock()

    def predict(self, frame: Any) -> Any:
        with self._infer_lock:
            return self._inner.predict(frame)

    def predict_batch(self, frames: Any) -> Any:
        # Exposed so worker.inference_batcher takes its batch path instead of the
        # per-frame fallback (1 lock + 1 thread hop for the whole batch rather
        # than N). InsightFace ONNX isn't thread-safe, hence the per-instance lock.
        with self._infer_lock:
            return self._inner.predict_batch(frames)

    def get_embedding(self, frame: Any) -> Any:
        with self._infer_lock:
            return self._inner.get_embedding(frame)


@dataclass
class _FaceRefEntry:
    raw: FaceRecognizer
    wrapper: ThreadSafeFaceWrapper
    ref: int


_yolo_entries: dict[tuple[Any, ...], _RefEntry] = {}
_face_entries: dict[tuple[Any, ...], _FaceRefEntry] = {}

# Release callbacks kept until process exit so warmup keeps models resident.
_warmup_releases: list[Callable[[], None]] = []


def _release_yolo(key: tuple[Any, ...]) -> None:
    with _lock:
        ent = _yolo_entries.get(key)
        if not ent:
            return
        ent.ref -= 1
        if ent.ref <= 0:
            try:
                ent.model.unload()
            except Exception:
                logger.exception("model_cache YOLO unload failed key=%s", key)
            del _yolo_entries[key]
            logger.info("model_cache YOLO evicted key=%s", key)


def _release_face(key: tuple[Any, ...]) -> None:
    with _lock:
        ent = _face_entries.get(key)
        if not ent:
            return
        ent.ref -= 1
        if ent.ref <= 0:
            try:
                ent.raw.unload()
            except Exception:
                logger.exception("model_cache face unload failed key=%s", key)
            del _face_entries[key]
            logger.info("model_cache face evicted key=%s", key)


def acquire_yolo(
    device: str, model_path: str | None
) -> tuple[YOLODetector, Callable[[], None]]:
    """Share one loaded YOLO per (device, weights file). Thresholds are passed per ``predict()``."""
    yolo_dev = effective_yolo_device(device)
    eff = canonical_yolo_weights_path(model_path)
    key = (yolo_dev, eff)
    with _lock:
        ent = _yolo_entries.get(key)
        if ent is not None:
            ent.ref += 1
            logger.debug("model_cache YOLO reuse key=%s ref=%s", key, ent.ref)
            return ent.model, (lambda k=key: _release_yolo(k))

        det = YOLODetector(
            model_path=eff,
            confidence=_float_env("DEFAULT_CONFIDENCE_THRESHOLD", 0.5),
            nms_threshold=_float_env("DEFAULT_NMS_THRESHOLD", 0.4),
            device=yolo_dev,
        )
        det.load()
        _yolo_entries[key] = _RefEntry(det, 1)
        logger.info("model_cache YOLO created key=%s", key)
        return det, (lambda k=key: _release_yolo(k))


def acquire_face(
    device: str,
    bundle: str | None,
    det_size: tuple[int, int] = (640, 640),
) -> tuple[ThreadSafeFaceWrapper, Callable[[], None]]:
    name = bundle or "buffalo_l"
    key = (device, name, det_size)
    with _lock:
        ent = _face_entries.get(key)
        if ent is not None:
            ent.ref += 1
            logger.debug("model_cache face reuse key=%s ref=%s", key, ent.ref)
            return ent.wrapper, (lambda k=key: _release_face(k))

        fr = FaceRecognizer(model_path=bundle, det_size=det_size, device=device)
        skip_local = False
        try:
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback
            from ivap_vision.ai_core_face import ai_core_face_enabled

            skip_local = ai_core_face_enabled() and not ai_core_direct_fallback()
        except Exception:  # noqa: BLE001
            skip_local = False
        if not skip_local:
            fr.load()
        wrapper = ThreadSafeFaceWrapper(fr)
        _face_entries[key] = _FaceRefEntry(raw=fr, wrapper=wrapper, ref=1)
        logger.info("model_cache face created key=%s", key)
        return wrapper, (lambda k=key: _release_face(k))


def warm_models_on_startup(settings: ModelWarmupSettings) -> None:
    raw = (settings.WORKER_MODEL_WARMUP or "").strip().lower()
    if not raw:
        return
    tokens = {p.strip() for p in raw.split(",") if p.strip()}
    dev = (settings.WORKER_DEVICE or "cpu").strip() or "cpu"
    if "insightface" in tokens or "face" in tokens:
        # acquire_face → FaceRecognizer.load() runs a dummy infer to prime CUDA.
        _, rel = acquire_face(dev, None, (640, 640))
        _warmup_releases.append(rel)
        logger.info(
            "Warmup: InsightFace cached on %s (ref held until worker exit)", dev
        )
    if "yolo" in tokens:
        _, rel = acquire_yolo(dev, None)
        _warmup_releases.append(rel)
        logger.info(
            "Warmup: default YOLO cached on %s (ref held until worker exit)",
            effective_yolo_device(dev),
        )


def release_warmup_holds() -> None:
    """Call after all pipeline tasks have finished (e.g. worker shutdown)."""
    to_run = _warmup_releases[:]
    _warmup_releases.clear()
    for rel in to_run:
        try:
            rel()
        except Exception:
            logger.exception("Warmup release failed")


def evict_all_cached_models() -> int:
    """Unload และลบทุก entry ในแคช YOLO/InsightFace (ใช้เมื่อไม่มี pipeline/preview ที่ยังถือโมเดลอยู่)."""
    removed = 0
    with _lock:
        for key, ent in list(_yolo_entries.items()):
            try:
                ent.model.unload()
            except Exception:
                logger.exception("model_cache YOLO unload during evict key=%s", key)
            del _yolo_entries[key]
            removed += 1
        for key, ent in list(_face_entries.items()):
            try:
                ent.raw.unload()
            except Exception:
                logger.exception("model_cache face unload during evict key=%s", key)
            del _face_entries[key]
            removed += 1
    if removed:
        logger.info("model_cache evicted %d cached model entries", removed)
    return removed


def hot_reload_models_if_idle(
    settings: ModelWarmupSettings,
    *,
    active_pipelines: int,
    active_previews: int,
    active_face_enroll_jobs: int = 0,
    active_playground_jobs: int = 0,
) -> str:
    """ล้างแคชแล้ว warm ใหม่ — ข้ามถ้ายังมี pipeline / preview / enroll / playground ที่อาจถือโมเดลอยู่."""
    if active_pipelines > 0:
        logger.warning(
            "hot_reload_models skipped: active_pipelines=%d", active_pipelines
        )
        return "skipped_pipelines"
    if active_previews > 0:
        logger.warning("hot_reload_models skipped: active_previews=%d", active_previews)
        return "skipped_previews"
    if active_face_enroll_jobs > 0:
        logger.warning(
            "hot_reload_models skipped: active_face_enroll_jobs=%d",
            active_face_enroll_jobs,
        )
        return "skipped_face_enroll"
    if active_playground_jobs > 0:
        logger.warning(
            "hot_reload_models skipped: active_playground_jobs=%d",
            active_playground_jobs,
        )
        return "skipped_playground"
    release_warmup_holds()
    evict_all_cached_models()
    if (settings.WORKER_MODEL_WARMUP or "").strip():
        warm_models_on_startup(settings)
    return "reloaded"
