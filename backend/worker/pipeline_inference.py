"""Model load + cascading inference for pipeline runners."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from worker.config import get_worker_settings
from worker.face_matcher import match_face_async
from worker.inference_batcher import global_batcher
from worker.utils import (
    crop_frame_around_bbox,
    filter_detections_by_labels,
    offset_detection_bboxes,
)

logger = logging.getLogger(__name__)

_CUSTOM_LOGIC_STATE: dict[str, dict[str, dict[str, Any]]] = {}


def _load_single_model(
    model_type: str,
    model_path: str | None,
    confidence: float = 0.5,
    nms: float = 0.4,
    device: str | None = None,
) -> tuple[Any, Callable[[], None] | None]:
    """Phase 3.1 — resolve a ``model_type`` alias to its registered adapter.

    Returns the **underlying model instance** (e.g. :class:`YOLODetector` or
    :class:`FaceRecognizer`) for backwards-compat with ``inference_batcher``'s
    ``isinstance``-based dispatch; the adapter itself is created on the fly,
    loaded, and discarded — its ``release`` callback is what keeps the shared
    model cache from collecting the underlying weights too early.
    """
    from worker.adapters import get_adapter_class

    settings = get_worker_settings()
    dev = device or settings.WORKER_DEVICE
    adapter_cls = get_adapter_class(model_type)
    if adapter_cls is None:
        logger.warning("Unknown model type: %s, skipping", model_type)
        return None, None
    adapter = adapter_cls(
        model_path=model_path,
        device=dev,
        config={"confidence": confidence, "nms_threshold": nms},
    )
    try:
        adapter.load()
    except Exception:
        logger.exception(
            "Adapter %s failed to load (model_type=%s)",
            adapter_cls.__name__,
            model_type,
        )
        return None, None
    model = adapter.model
    # ``custom_logic`` returns the adapter itself as a truthy sentinel — the
    # cascading loop expects ``None`` here so that the step is no-op until the
    # Phase 3.3 plug-in registry handles it.
    if model_type == "custom_logic":
        return None, None
    return model, adapter.release


def _expand_cascade_models_config(
    ai_config: dict[str, Any],
    task: dict[str, Any],
) -> list[dict[str, Any]] | None:
    """Legacy preset rows only set ``cascade.models`` — expand for the worker loop."""
    models_config = ai_config.get("models")
    if isinstance(models_config, list) and models_config:
        return models_config

    cascade = ai_config.get("cascade") or {}
    if not cascade.get("enabled"):
        return None
    raw = cascade.get("models")
    if not isinstance(raw, list) or not raw:
        return None

    expanded: list[dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        role = row.get("role")
        fpath = row.get("file_path") or task.get("model_path")
        if role == "person_detection":
            expanded.append(
                {
                    "algorithm_code": "person_detection",
                    "model_type": "yolov8",
                    "model_path": fpath,
                    "confidence": 0.45,
                    "detection_labels": ["person"],
                }
            )
        elif role == "attribute_detection":
            expanded.append(
                {
                    "algorithm_code": "safety_helmet",
                    "model_type": "yolov8",
                    "model_path": fpath,
                    "confidence": 0.35,
                    "condition": "run_only_if_person_detected",
                    "crop_from_previous": True,
                    "crop_target_labels": ["person"],
                    "crop_padding": 0.12,
                }
            )
    return expanded or None


def _load_models(task: dict[str, Any]) -> dict[str, Any]:
    """Load single or multiple models based on ai_config.models[] array."""
    settings = get_worker_settings()
    ai_config = task.get("ai_config") or {}
    models_config = _expand_cascade_models_config(ai_config, task)
    dev = settings.WORKER_DEVICE

    if models_config and isinstance(models_config, list):
        loaded = {}
        for mcfg in models_config:
            code = mcfg.get("algorithm_code", mcfg.get("model_type", "unknown"))
            mtype = mcfg.get("model_type", task.get("model_type", "yolov8"))
            mpath = mcfg.get("model_path", task.get("model_path"))
            conf = mcfg.get("confidence", settings.DEFAULT_CONFIDENCE_THRESHOLD)
            nms = mcfg.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
            model, release = _load_single_model(mtype, mpath, conf, nms, device=dev)
            loaded[code] = {"model": model, "config": mcfg, "_release": release}
        return loaded

    model_type = task.get("model_type", "yolov8")
    confidence = ai_config.get(
        "confidence_threshold", settings.DEFAULT_CONFIDENCE_THRESHOLD
    )
    nms = ai_config.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
    model, release = _load_single_model(
        model_type, task.get("model_path"), confidence, nms, device=dev
    )
    return {"primary": {"model": model, "config": ai_config, "_release": release}}


async def _run_cascading_inference(
    loaded_models: dict[str, Any],
    frame,
    frame_count: int,
    task: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run multi-model cascading inference on a single frame using InferenceBatcher."""
    all_detections: list[dict[str, Any]] = []
    codes = list(loaded_models.keys())

    # Per-pipeline scratch dict so custom_logic plug-ins (loitering, dwell_time…)
    # can remember things across frames.
    pipeline_id = (task or {}).get("pipeline_id") or "_anon"
    custom_state_root = _CUSTOM_LOGIC_STATE.setdefault(str(pipeline_id), {})

    for idx, code in enumerate(codes):
        entry = loaded_models[code]
        model = entry["model"]
        mcfg = entry["config"]

        # Phase 3.3 — custom_logic cascade step.
        if (mcfg or {}).get("model_type") == "custom_logic":
            condition = mcfg.get("condition")
            if condition == "run_only_if_person_detected":
                if not any(d.get("label") == "person" for d in all_detections):
                    continue
            interval = mcfg.get("interval_frames")
            if interval and frame_count % interval != 0:
                continue
            try:
                from worker.custom_logic import evaluate as _eval_custom_logic
            except Exception:
                _eval_custom_logic = None  # type: ignore[assignment]
            if _eval_custom_logic is None:
                continue
            previous = all_detections
            src = mcfg.get("crop_source_algorithm_code")
            if isinstance(src, str) and src.strip():
                previous = [
                    d for d in all_detections if d.get("algorithm_code") == src.strip()
                ]
            new_dets = _eval_custom_logic(
                str(mcfg.get("algorithm_code") or code),
                frame=frame,
                previous_detections=previous,
                state=custom_state_root.setdefault(code, {}),
                config=mcfg,
            )
            for d in new_dets:
                d.setdefault("algorithm_code", code)
            all_detections.extend(new_dets)
            continue

        if model is None:
            continue

        condition = mcfg.get("condition")
        if condition == "run_only_if_person_detected":
            if not any(d.get("label") == "person" for d in all_detections):
                continue

        interval = mcfg.get("interval_frames")
        if interval and frame_count % interval != 0:
            continue

        if mcfg.get("crop_from_previous") and idx > 0:
            raw_labels = mcfg.get("crop_target_labels")
            if isinstance(raw_labels, list) and raw_labels:
                labels = {str(x).strip() for x in raw_labels if str(x).strip()}
            else:
                labels = {"person"}
            src = mcfg.get("crop_source_algorithm_code")
            if isinstance(src, str) and src.strip():
                pool = [
                    d for d in all_detections if d.get("algorithm_code") == src.strip()
                ]
            else:
                prev = codes[idx - 1]
                pool = [d for d in all_detections if d.get("algorithm_code") == prev]

            bboxes = []
            for d in pool:
                lab = str(d.get("label") or "")
                if lab in labels:
                    b = d.get("bbox")
                    if isinstance(b, (list, tuple)) and len(b) == 4:
                        bboxes.append([float(x) for x in b])

            padding = float(mcfg.get("crop_padding", 0.08))
            fallback = str(mcfg.get("crop_fallback", "full_frame"))
            if not bboxes:
                if fallback == "skip_step":
                    continue
                else:
                    bboxes = [None]

            algo_detections = []
            for bbox in bboxes:
                work_frame = frame
                off_x, off_y = 0.0, 0.0
                if bbox is not None:
                    cropped, (off_x, off_y) = crop_frame_around_bbox(
                        frame, bbox, padding
                    )
                    if (
                        cropped is not None
                        and cropped.size > 0
                        and cropped.shape[0] > 3
                        and cropped.shape[1] > 3
                    ):
                        work_frame = cropped
                    else:
                        continue
                try:
                    detections = await global_batcher.enqueue_frame(
                        code, work_frame, model, mcfg, task or {}, frame_count
                    )
                    offset_detection_bboxes(detections, off_x, off_y)
                    for d in detections:
                        d["algorithm_code"] = code
                    algo_detections.extend(
                        filter_detections_by_labels(
                            detections, mcfg.get("detection_labels")
                        )
                    )
                except Exception:
                    logger.exception("Inference error for algorithm %s", code)

            all_detections.extend(algo_detections)
            continue

        try:
            detections = await global_batcher.enqueue_frame(
                code, frame, model, mcfg, task or {}, frame_count
            )
            for d in detections:
                d["algorithm_code"] = code
            all_detections.extend(
                filter_detections_by_labels(detections, mcfg.get("detection_labels"))
            )
        except Exception:
            logger.exception("Inference error for algorithm %s", code)

    if task:
        company_id = task.get("company_id")
        settings = get_worker_settings()
        face_threshold = (task.get("ai_config") or {}).get("face_threshold", 0.6)

        for det in all_detections:
            if det.get("label") != "face" or "embedding" not in det:
                continue
            try:
                result = await match_face_async(
                    det["embedding"],
                    company_id,
                    settings.DATABASE_URL,
                    threshold=face_threshold,
                )
                if result:
                    det["matched_user"] = result["full_name"]
                    det["matched_user_id"] = result["user_id"]
                    det["similarity"] = result["similarity"]
                    det["label"] = f"face:{result['full_name']}"
                else:
                    det["matched_user"] = None
                    det["label"] = "face:Unknown"
            except Exception:
                logger.exception("Face matching failed for detection")

    return all_detections
