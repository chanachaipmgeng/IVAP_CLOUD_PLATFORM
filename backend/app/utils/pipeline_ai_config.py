"""Validate ``ai_config`` for pipelines (cascade ``models[]`` and related keys)."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import BadRequestException

MAX_CASCADE_MODELS = 10

_LEGACY_ALLOWED_MODEL_TYPES = frozenset(
    {
        "yolov8",
        "yolo",
        "object_detection",
        "yolov8_pose",
        "yolov8_seg",
        "insightface",
        "face_recognition",
        "face",
        "custom_logic",
    }
)


def get_supported_model_types() -> frozenset[str]:
    """Phase 3.2 — Resolve allowed model_type aliases from the adapter registry.

    Importing :mod:`worker.adapters` here would force the API process to pull
    Ultralytics / InsightFace into memory just to validate pipeline configs,
    which is wasteful for read-only workloads. We do a best-effort import and
    fall back to the legacy frozen set when the worker namespace isn't
    available (e.g. in some unit tests).
    """
    try:
        from worker.adapters import supported_model_types  # type: ignore[import]

        types = set(supported_model_types())
        if types:
            return frozenset(types | _LEGACY_ALLOWED_MODEL_TYPES)
    except Exception:  # pragma: no cover - worker import is optional
        pass
    return _LEGACY_ALLOWED_MODEL_TYPES


# Backwards-compat alias — old code paths read ``ALLOWED_MODEL_TYPES`` directly.
ALLOWED_MODEL_TYPES = _LEGACY_ALLOWED_MODEL_TYPES

ALLOWED_CONDITIONS = frozenset({"run_only_if_person_detected"})

MAX_ROI_POLYGON_POINTS = 32

ALLOWED_EVENT_LABEL_MODES = frozenset({"any", "include", "exclude"})
MAX_EVENT_LABELS = 50
MAX_EVENT_LABEL_LEN = 128

ALLOWED_NOTIFY_CHANNEL_KEYS = frozenset(
    {"line", "webhook", "email", "telegram", "discord"},
)
MAX_EVENT_TYPES_IN_NOTIFY = 50
MAX_EVENT_TYPE_STR_LEN = 128
MAX_ANNOTATION_STYLE_KEYS = 50
MAX_ANNOTATION_LABEL_LEN = 128


def _validate_event_media(ai_config: dict[str, Any]) -> None:
    em = ai_config.get("event_media")
    if em is None:
        return
    if not isinstance(em, dict):
        raise BadRequestException(detail="ai_config.event_media must be an object")
    for k in ("record_snapshot", "record_clip"):
        v = em.get(k)
        if v is None:
            continue
        if not isinstance(v, bool):
            raise BadRequestException(
                detail=f"ai_config.event_media.{k} must be a boolean if set",
            )


def _validate_notify_config(ai_config: dict[str, Any]) -> None:
    n = ai_config.get("notify")
    if n is None:
        return
    if not isinstance(n, dict):
        raise BadRequestException(detail="ai_config.notify must be an object")
    en = n.get("enabled")
    if en is not None and not isinstance(en, bool):
        raise BadRequestException(
            detail="ai_config.notify.enabled must be a boolean if set"
        )
    et = n.get("for_event_types")
    if et is not None:
        if not isinstance(et, list):
            raise BadRequestException(
                detail="ai_config.notify.for_event_types must be an array of strings",
            )
        if len(et) > MAX_EVENT_TYPES_IN_NOTIFY:
            raise BadRequestException(
                detail=f"ai_config.notify.for_event_types cannot have more than {MAX_EVENT_TYPES_IN_NOTIFY} entries",
            )
        seen: set[str] = set()
        for i, item in enumerate(et):
            if not isinstance(item, str) or not item.strip():
                raise BadRequestException(
                    detail=f"ai_config.notify.for_event_types[{i}] must be a non-empty string",
                )
            s = item.strip()
            if len(s) > MAX_EVENT_TYPE_STR_LEN:
                raise BadRequestException(
                    detail=f"ai_config.notify.for_event_types[{i}] exceeds maximum length {MAX_EVENT_TYPE_STR_LEN}",
                )
            key = s.casefold()
            if key in seen:
                raise BadRequestException(
                    detail=f"ai_config.notify.for_event_types: duplicate after case-insensitive match: {s!r}",
                )
            seen.add(key)
    cs = n.get("channel_subset")
    if cs is not None:
        if not isinstance(cs, list):
            raise BadRequestException(
                detail="ai_config.notify.channel_subset must be an array of channel keys",
            )
        for i, ch in enumerate(cs):
            if not isinstance(ch, str) or not ch.strip():
                raise BadRequestException(
                    detail=f"ai_config.notify.channel_subset[{i}] must be a non-empty string",
                )
            c = ch.strip().lower()
            if c not in ALLOWED_NOTIFY_CHANNEL_KEYS:
                raise BadRequestException(
                    detail=f"ai_config.notify.channel_subset[{i}] has unsupported value: {ch!r}",
                )


def _validate_annotation_style(ai_config: dict[str, Any]) -> None:
    a = ai_config.get("annotation_style")
    if a is None:
        return
    if not isinstance(a, dict):
        raise BadRequestException(detail="ai_config.annotation_style must be an object")
    for group_name in ("by_label", "by_algorithm_code"):
        m = a.get(group_name)
        if m is None:
            continue
        if not isinstance(m, dict):
            raise BadRequestException(
                detail=f"ai_config.annotation_style.{group_name} must be an object",
            )
        if len(m) > MAX_ANNOTATION_STYLE_KEYS:
            raise BadRequestException(
                detail=f"ai_config.annotation_style.{group_name} cannot have more than {MAX_ANNOTATION_STYLE_KEYS} keys",
            )
        for k, v in m.items():
            if not isinstance(k, str) or not k.strip():
                raise BadRequestException(
                    detail=f"ai_config.annotation_style.{group_name} has invalid key",
                )
            if not isinstance(v, dict):
                raise BadRequestException(
                    detail=f"ai_config.annotation_style.{group_name}[{k!r}] must be an object",
                )
            lab = v.get("label")
            if lab is not None:
                if not isinstance(lab, str):
                    raise BadRequestException(
                        detail=f"ai_config.annotation_style.{group_name}[{k!r}].label must be a string if set",
                    )
                if len(lab) > MAX_ANNOTATION_LABEL_LEN:
                    raise BadRequestException(
                        detail=f"ai_config.annotation_style.{group_name}[{k!r}].label exceeds maximum length {MAX_ANNOTATION_LABEL_LEN}",
                    )
            bgr = v.get("bgr")
            if bgr is not None:
                if not isinstance(bgr, (list, tuple)) or len(bgr) != 3:
                    raise BadRequestException(
                        detail=f"ai_config.annotation_style.{group_name}[{k!r}].bgr must be an array of 3 numbers (BGR)",
                    )
                for j, c in enumerate(bgr):
                    try:
                        n = int(c)  # type: ignore[arg-type]
                    except (TypeError, ValueError):
                        raise BadRequestException(
                            detail=f"ai_config.annotation_style.{group_name}[{k!r}].bgr[{j}] must be an integer 0–255",
                        ) from None
                    if not 0 <= n <= 255:
                        raise BadRequestException(
                            detail=f"ai_config.annotation_style.{group_name}[{k!r}].bgr[{j}] must be between 0 and 255",
                        )


def _validate_roi_config(ai_config: dict[str, Any]) -> None:
    """Optional ``roi_polygon`` or ``roi_rect`` (normalized 0–1); mutually exclusive."""
    poly = ai_config.get("roi_polygon")
    rect = ai_config.get("roi_rect")
    if poly is None and rect is None:
        return
    if poly is not None and rect is not None:
        raise BadRequestException(
            detail="ai_config cannot set both roi_polygon and roi_rect; use one",
        )
    if poly is not None:
        if not isinstance(poly, list):
            raise BadRequestException(detail="ai_config.roi_polygon must be an array")
        if len(poly) < 3 or len(poly) > MAX_ROI_POLYGON_POINTS:
            raise BadRequestException(
                detail=f"ai_config.roi_polygon must have 3–{MAX_ROI_POLYGON_POINTS} points",
            )
        for i, p in enumerate(poly):
            if not isinstance(p, dict):
                raise BadRequestException(
                    detail=f"ai_config.roi_polygon[{i}] must be an object"
                )
            for k in ("x", "y"):
                if k not in p:
                    raise BadRequestException(
                        detail=f"ai_config.roi_polygon[{i}] must include {k}",
                    )
                try:
                    v = float(p[k])
                except (TypeError, ValueError):
                    raise BadRequestException(
                        detail=f"ai_config.roi_polygon[{i}].{k} must be a number",
                    ) from None
                if not 0.0 <= v <= 1.0:
                    raise BadRequestException(
                        detail=f"ai_config.roi_polygon[{i}].{k} must be between 0 and 1",
                    )
        return
    if rect is not None:
        if not isinstance(rect, dict):
            raise BadRequestException(detail="ai_config.roi_rect must be an object")
        for k in ("x", "y", "w", "h"):
            if k not in rect:
                raise BadRequestException(detail=f"ai_config.roi_rect must include {k}")
            try:
                v = float(rect[k])
            except (TypeError, ValueError):
                raise BadRequestException(
                    detail=f"ai_config.roi_rect.{k} must be a number",
                ) from None
            if not 0.0 <= v <= 1.0:
                raise BadRequestException(
                    detail=f"ai_config.roi_rect.{k} must be between 0 and 1",
                )
        x, y, w, h = (
            float(rect["x"]),
            float(rect["y"]),
            float(rect["w"]),
            float(rect["h"]),
        )
        if x + w > 1.0 + 1e-9 or y + h > 1.0 + 1e-9:
            raise BadRequestException(
                detail="ai_config.roi_rect x+w and y+h must not exceed 1",
            )


def _validate_schedule_config(ai_config: dict[str, Any]) -> None:
    """Validate the schedule logic if provided."""
    schedule = ai_config.get("schedule")
    if schedule is None:
        return
    if not isinstance(schedule, dict):
        raise BadRequestException(detail="ai_config.schedule must be an object")

    for k in ("enabled", "days", "time_start", "time_end"):
        if k not in schedule:
            raise BadRequestException(detail=f"ai_config.schedule must include {k}")

    if not isinstance(schedule["enabled"], bool):
        raise BadRequestException(detail="ai_config.schedule.enabled must be a boolean")

    days_list = schedule["days"]
    if not isinstance(days_list, list):
        raise BadRequestException(
            detail="ai_config.schedule.days must be a list of strings"
        )

    allowed_days = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
    for day in days_list:
        if day not in allowed_days:
            raise BadRequestException(
                detail=f"Invalid day in ai_config.schedule.days: {day}"
            )

    for k in ("time_start", "time_end"):
        t_val = schedule[k]
        if not isinstance(t_val, str) or len(t_val) != 5 or ":" not in t_val:
            raise BadRequestException(
                detail=f"ai_config.schedule.{k} must be HH:MM format"
            )


def _validate_event_label_filter(ai_config: dict[str, Any]) -> None:
    """
    Optional per-pipeline event filter for **non-face** YOLO / object labels.

    - ``event_label_mode`` = ``any`` (default if absent): same as before — any
      non-face detection over threshold can trigger.
    - ``include``: only those labels in ``event_labels`` can trigger.
    - ``exclude``: any non-face label *not* in ``event_labels`` can trigger.
    """
    mode = ai_config.get("event_label_mode")
    if mode is None:
        return
    if not isinstance(mode, str) or mode not in ALLOWED_EVENT_LABEL_MODES:
        raise BadRequestException(
            detail=f"ai_config.event_label_mode must be one of: {', '.join(sorted(ALLOWED_EVENT_LABEL_MODES))}",
        )
    if mode == "any":
        return
    raw = ai_config.get("event_labels")
    if not isinstance(raw, list) or not raw:
        raise BadRequestException(
            detail="ai_config.event_labels is required and must be a non-empty array when event_label_mode is 'include' or 'exclude'",
        )
    if len(raw) > MAX_EVENT_LABELS:
        raise BadRequestException(
            detail=f"ai_config.event_labels cannot have more than {MAX_EVENT_LABELS} entries",
        )
    seen: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, str) or not item.strip():
            raise BadRequestException(
                detail=f"ai_config.event_labels[{i}] must be a non-empty string",
            )
        s = item.strip()
        if len(s) > MAX_EVENT_LABEL_LEN:
            raise BadRequestException(
                detail=f"ai_config.event_labels[{i}] exceeds maximum length {MAX_EVENT_LABEL_LEN}",
            )
        key = s.casefold()
        if key in seen:
            raise BadRequestException(
                detail=f"ai_config.event_labels: duplicate after case-insensitive match: {s!r}",
            )
        seen.add(key)


def _validate_clip_recording(ai_config: dict[str, Any]) -> None:
    """Worker ``pipeline_runner``: pre/post buffer seconds and clip encode FPS."""
    for key, lo, hi in (
        ("clip_pre_seconds", 0.0, 120.0),
        ("clip_post_seconds", 0.0, 120.0),
    ):
        v = ai_config.get(key)
        if v is None:
            continue
        try:
            n = float(v)
        except (TypeError, ValueError):
            raise BadRequestException(
                detail=f"ai_config.{key} must be a number"
            ) from None
        if n < lo or n > hi:
            raise BadRequestException(
                detail=f"ai_config.{key} must be between {lo} and {hi}",
            )
    fps = ai_config.get("clip_fps")
    if fps is None:
        return
    try:
        f = int(fps)
    except (TypeError, ValueError):
        raise BadRequestException(
            detail="ai_config.clip_fps must be an integer"
        ) from None
    if f < 1 or f > 30:
        raise BadRequestException(detail="ai_config.clip_fps must be between 1 and 30")


def _normalize_bbox_overlay(ai_config: dict[str, Any]) -> None:
    """Always stream a clean frame + per-frame metadata for client overlay."""
    v = ai_config.get("bbox_overlay")
    if v is not None and not isinstance(v, bool):
        raise BadRequestException(detail="ai_config.bbox_overlay must be a boolean")
    ai_config["bbox_overlay"] = True


def _validate_stream_jpeg_quality(ai_config: dict[str, Any]) -> None:
    v = ai_config.get("stream_jpeg_quality")
    if v is None:
        return
    try:
        q = int(v)
    except (TypeError, ValueError):
        raise BadRequestException(
            detail="ai_config.stream_jpeg_quality must be an integer"
        ) from None
    if q < 50 or q > 95:
        raise BadRequestException(
            detail="ai_config.stream_jpeg_quality must be between 50 and 95",
        )


def _validate_motion_skip(ai_config: dict[str, Any]) -> None:
    v = ai_config.get("motion_skip_inference")
    if v is None:
        return
    if not isinstance(v, bool):
        raise BadRequestException(
            detail="ai_config.motion_skip_inference must be a boolean"
        )
    thr = ai_config.get("motion_skip_threshold", 4.0)
    try:
        t = float(thr)
    except (TypeError, ValueError):
        raise BadRequestException(
            detail="ai_config.motion_skip_threshold must be a number"
        ) from None
    if t < 0 or t > 255:
        raise BadRequestException(
            detail="ai_config.motion_skip_threshold must be between 0 and 255",
        )


def validate_pipeline_ai_config(ai_config: dict[str, Any] | None) -> None:
    """
    Raise ``BadRequestException`` if ``ai_config`` is structurally invalid.

    Empty or missing ``models`` is allowed (single-model pipeline uses ``model_id`` only).
    """
    if not ai_config:
        return

    _validate_roi_config(ai_config)
    _validate_schedule_config(ai_config)
    _validate_event_label_filter(ai_config)
    _validate_event_media(ai_config)
    _validate_clip_recording(ai_config)
    _validate_notify_config(ai_config)
    _validate_annotation_style(ai_config)
    _validate_motion_skip(ai_config)
    _normalize_bbox_overlay(ai_config)
    _validate_stream_jpeg_quality(ai_config)

    models = ai_config.get("models")
    if models is None:
        return
    if not isinstance(models, list):
        raise BadRequestException(detail="ai_config.models must be a JSON array")
    if len(models) > MAX_CASCADE_MODELS:
        raise BadRequestException(
            detail=f"ai_config.models cannot have more than {MAX_CASCADE_MODELS} entries",
        )

    seen_codes: set[str] = set()
    for i, raw in enumerate(models):
        if not isinstance(raw, dict):
            raise BadRequestException(detail=f"ai_config.models[{i}] must be an object")

        code = raw.get("algorithm_code")
        if not isinstance(code, str) or not code.strip():
            raise BadRequestException(
                detail=f"ai_config.models[{i}].algorithm_code is required and must be a non-empty string",
            )
        code_norm = code.strip()
        if code_norm in seen_codes:
            raise BadRequestException(
                detail=f"Duplicate algorithm_code in ai_config.models: {code_norm!r}",
            )
        seen_codes.add(code_norm)

        mtype = raw.get("model_type")
        if not isinstance(mtype, str) or not mtype.strip():
            raise BadRequestException(
                detail=f"ai_config.models[{i}].model_type is required and must be a non-empty string",
            )
        if mtype.strip() not in get_supported_model_types():
            raise BadRequestException(
                detail=f"ai_config.models[{i}].model_type has unsupported value: {mtype!r}",
            )

        mp = raw.get("model_path")
        if mp is not None:
            if not isinstance(mp, str):
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].model_path must be a string or omitted",
                )
            if len(mp) > 2048:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].model_path exceeds maximum length",
                )

        for key, lo, hi in (
            ("confidence", 0.0, 1.0),
            ("nms_threshold", 0.0, 1.0),
            ("event_threshold", 0.0, 1.0),
        ):
            val = raw.get(key)
            if val is None:
                continue
            try:
                num = float(val)
            except (TypeError, ValueError):
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].{key} must be a number",
                ) from None
            if not lo < num <= hi:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].{key} must be in ({lo}, {hi}]",
                )

        interval = raw.get("interval_frames")
        if interval is not None:
            try:
                iv = int(interval)
            except (TypeError, ValueError):
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].interval_frames must be an integer",
                ) from None
            if iv < 1 or iv > 10_000:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].interval_frames must be between 1 and 10000",
                )

        cond = raw.get("condition")
        if cond is not None:
            if not isinstance(cond, str) or cond not in ALLOWED_CONDITIONS:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].condition has unsupported value: {cond!r}",
                )

        cfp = raw.get("crop_from_previous")
        if cfp is not None and not isinstance(cfp, bool):
            raise BadRequestException(
                detail=f"ai_config.models[{i}].crop_from_previous must be a boolean",
            )
        cp = raw.get("crop_padding")
        if cp is not None:
            try:
                cpv = float(cp)
            except (TypeError, ValueError):
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].crop_padding must be a number",
                ) from None
            if not 0.0 <= cpv <= 0.5:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].crop_padding must be between 0 and 0.5",
                )
        ctl = raw.get("crop_target_labels")
        if ctl is not None:
            if not isinstance(ctl, list) or len(ctl) > 20:
                raise BadRequestException(
                    detail=f"ai_config.models[{i}].crop_target_labels must be an array of ≤20 strings",
                )
            for j, lab in enumerate(ctl):
                if not isinstance(lab, str) or not lab.strip():
                    raise BadRequestException(
                        detail=f"ai_config.models[{i}].crop_target_labels[{j}] must be a non-empty string",
                    )
        csa = raw.get("crop_source_algorithm_code")
        if (
            csa is not None
            and csa != ""
            and (not isinstance(csa, str) or not csa.strip())
        ):
            raise BadRequestException(
                detail=f"ai_config.models[{i}].crop_source_algorithm_code must be a non-empty string or omitted",
            )
        cf = raw.get("crop_fallback")
        if cf is not None and cf not in ("skip_step", "full_frame"):
            raise BadRequestException(
                detail=f"ai_config.models[{i}].crop_fallback must be 'skip_step' or 'full_frame'",
            )
