"""Prometheus metrics for inference + training workers.

Exposes an HTTP server on ``WorkerSettings.METRICS_PORT`` (default 9100 for
inference, 9101 for training-worker). Metrics are intentionally separate from
the API process registry — Prometheus scrapes both.

Metric naming follows the `ai_vision_*` namespace to avoid collisions with the
FastAPI instrumentator that already exposes generic `http_*` metrics.
"""

from __future__ import annotations

import logging
import threading
import time
from contextlib import contextmanager
from typing import Any

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    start_http_server,
)

logger = logging.getLogger(__name__)

# ── Worker-local registry (separate from API process) ──────────────────────
# Using a dedicated registry so importing this module from the API process
# (e.g. in tests) doesn't double-register with default_registry.
worker_registry = CollectorRegistry()

# ── Inference metrics ──────────────────────────────────────────────────────
ai_inference_duration = Histogram(
    "ai_vision_inference_duration_seconds",
    "AI model inference latency per batch",
    ["model_code", "model_type", "backend"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
    registry=worker_registry,
)
ai_inference_batch_size = Histogram(
    "ai_vision_inference_batch_size",
    "Frames per inference batch",
    ["model_code"],
    buckets=[1, 2, 4, 8, 16, 32],
    registry=worker_registry,
)
ai_inference_errors = Counter(
    "ai_vision_inference_errors_total",
    "Inference errors",
    ["model_code", "error_type"],
    registry=worker_registry,
)
ai_detection_count = Counter(
    "ai_vision_detection_count_total",
    "Total detections produced",
    ["detection_type", "model_code"],
    registry=worker_registry,
)
triton_face_embed_frames = Counter(
    "ai_vision_triton_face_embed_frames_total",
    "Aligned face crops embedded, by backend (triton vs local_fallback)",
    ["backend"],
    registry=worker_registry,
)
ai_detection_confidence = Histogram(
    "ai_vision_detection_confidence",
    "Detection confidence distribution",
    ["model_code"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99],
    registry=worker_registry,
)
ai_events_published = Counter(
    "ai_vision_events_published_total",
    "Events published to Redis/Kafka",
    ["event_type", "pipeline_id"],
    registry=worker_registry,
)

# ── Pipeline / stream metrics ──────────────────────────────────────────────
pipeline_active = Gauge(
    "ai_vision_pipelines_active",
    "Active inference pipelines on this worker",
    registry=worker_registry,
)
task_queue_length = Gauge(
    "ai_vision_task_queue_length",
    "Redis LLEN of ai_vision:task_queue (pending start/stop commands)",
    registry=worker_registry,
)
pipeline_frames_total = Counter(
    "ai_vision_pipeline_frames_total",
    "Frames processed per pipeline",
    ["pipeline_id", "stage"],  # stage: read / ai / publish
    registry=worker_registry,
)
pipeline_fps = Gauge(
    "ai_vision_pipeline_fps",
    "Rolling FPS per pipeline",
    ["pipeline_id"],
    registry=worker_registry,
)
pipeline_reconnects = Counter(
    "ai_vision_pipeline_reconnects_total",
    "RTSP reconnect attempts",
    ["pipeline_id"],
    registry=worker_registry,
)
pipeline_status_changes = Counter(
    "ai_vision_pipeline_status_changes_total",
    "Pipeline status transitions",
    ["from_status", "to_status"],
    registry=worker_registry,
)
camera_health_score = Gauge(
    "ai_vision_camera_health_score",
    "0-100 health score per camera (Phase 4.6)",
    ["camera_id"],
    registry=worker_registry,
)
camera_blur_score = Gauge(
    "ai_vision_camera_blur_score",
    "Laplacian variance (lower = blurrier)",
    ["camera_id"],
    registry=worker_registry,
)
camera_brightness = Gauge(
    "ai_vision_camera_brightness",
    "Average brightness 0-255",
    ["camera_id"],
    registry=worker_registry,
)

# ── Training metrics (training-worker process) ─────────────────────────────
training_jobs_active = Gauge(
    "ai_vision_training_jobs_active",
    "Active training jobs",
    registry=worker_registry,
)
training_jobs_total = Counter(
    "ai_vision_training_jobs_total",
    "Total training jobs processed",
    ["status"],  # completed / failed / cancelled
    registry=worker_registry,
)
training_epoch_duration = Histogram(
    "ai_vision_training_epoch_duration_seconds",
    "Per-epoch training duration",
    ["base_model"],
    buckets=[5, 10, 30, 60, 120, 300, 600, 1800],
    registry=worker_registry,
)
training_final_metric = Gauge(
    "ai_vision_training_final_metric",
    "Final training metric value",
    ["job_id", "metric"],  # metric: mAP50, mAP50-95, precision, recall
    registry=worker_registry,
)

# ── GPU resource metrics (best-effort) ─────────────────────────────────────
gpu_memory_allocated_mb = Gauge(
    "ai_vision_gpu_memory_allocated_mb",
    "CUDA memory allocated (MB)",
    registry=worker_registry,
)
gpu_memory_reserved_mb = Gauge(
    "ai_vision_gpu_memory_reserved_mb",
    "CUDA memory reserved (MB)",
    registry=worker_registry,
)

# ── Server lifecycle ───────────────────────────────────────────────────────
_started: bool = False
_server_thread: threading.Thread | None = None
_lock = threading.Lock()


def start_metrics_server(port: int = 9100) -> bool:
    """Start prometheus exporter HTTP server in a background thread.

    Idempotent — calling multiple times is a no-op. Returns True on success.
    """
    global _started, _server_thread
    with _lock:
        if _started:
            return True
        try:
            start_http_server(port, registry=worker_registry)
            _started = True
            logger.info("Prometheus metrics exporter listening on :%d", port)
            return True
        except OSError as exc:
            logger.warning("Failed to start metrics server on :%d: %s", port, exc)
            return False
        except Exception:
            logger.exception("Unexpected error starting metrics exporter")
            return False


def is_started() -> bool:
    return _started


# ── Helper context managers ────────────────────────────────────────────────


@contextmanager
def measure_inference(
    model_code: str, model_type: str = "unknown", backend: str = "local"
):
    """Time an inference call and record duration + error if it raises."""
    t0 = time.monotonic()
    try:
        yield
    except Exception as exc:
        ai_inference_errors.labels(
            model_code=model_code, error_type=type(exc).__name__
        ).inc()
        raise
    finally:
        dt = time.monotonic() - t0
        ai_inference_duration.labels(
            model_code=model_code, model_type=model_type, backend=backend
        ).observe(dt)


def record_detections(model_code: str, detections: list[dict[str, Any]]) -> None:
    """Increment detection_count + confidence histogram from a batch result."""
    if not detections:
        return
    for det in detections:
        label = str(det.get("label") or "unknown")
        conf = det.get("confidence")
        ai_detection_count.labels(detection_type=label, model_code=model_code).inc()
        if isinstance(conf, (int, float)) and 0 <= float(conf) <= 1:
            ai_detection_confidence.labels(model_code=model_code).observe(float(conf))


def record_event_published(event_type: str, pipeline_id: str) -> None:
    ai_events_published.labels(event_type=event_type, pipeline_id=pipeline_id).inc()


def record_pipeline_status_change(from_status: str, to_status: str) -> None:
    pipeline_status_changes.labels(from_status=from_status, to_status=to_status).inc()


def update_gpu_memory() -> None:
    """Best-effort CUDA memory snapshot — no-op when torch/CUDA unavailable."""
    try:
        import torch

        if torch.cuda.is_available():
            gpu_memory_allocated_mb.set(
                float(torch.cuda.memory_allocated()) / (1024 * 1024)
            )
            gpu_memory_reserved_mb.set(
                float(torch.cuda.memory_reserved()) / (1024 * 1024)
            )
    except Exception:
        pass


def record_camera_health(
    camera_id: str,
    *,
    health: float | None = None,
    blur: float | None = None,
    brightness: float | None = None,
) -> None:
    """Best-effort gauges for per-camera quality scoring (Phase 4.6)."""
    if not camera_id:
        return
    if health is not None:
        try:
            camera_health_score.labels(camera_id=camera_id).set(float(health))
        except Exception:
            pass
    if blur is not None:
        try:
            camera_blur_score.labels(camera_id=camera_id).set(float(blur))
        except Exception:
            pass
    if brightness is not None:
        try:
            camera_brightness.labels(camera_id=camera_id).set(float(brightness))
        except Exception:
            pass


def render_latest() -> bytes:
    """For testing — returns the current registry as bytes."""
    return generate_latest(worker_registry)


__all__ = [
    "CONTENT_TYPE_LATEST",
    "ai_detection_confidence",
    "ai_detection_count",
    "ai_events_published",
    "ai_inference_batch_size",
    "ai_inference_duration",
    "ai_inference_errors",
    "camera_blur_score",
    "camera_brightness",
    "camera_health_score",
    "gpu_memory_allocated_mb",
    "gpu_memory_reserved_mb",
    "is_started",
    "measure_inference",
    "pipeline_active",
    "pipeline_fps",
    "pipeline_frames_total",
    "pipeline_reconnects",
    "pipeline_status_changes",
    "record_camera_health",
    "record_detections",
    "record_event_published",
    "record_pipeline_status_change",
    "render_latest",
    "start_metrics_server",
    "training_epoch_duration",
    "training_final_metric",
    "training_jobs_active",
    "training_jobs_total",
    "triton_face_embed_frames",
    "update_gpu_memory",
    "worker_registry",
]
