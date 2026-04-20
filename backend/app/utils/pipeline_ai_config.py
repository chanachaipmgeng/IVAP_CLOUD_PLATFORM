"""Validate ``ai_config`` for pipelines (cascade ``models[]`` and related keys)."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import BadRequestException

MAX_CASCADE_MODELS = 10

ALLOWED_MODEL_TYPES = frozenset({
    "yolov8",
    "yolo",
    "object_detection",
    "yolov8_pose",
    "insightface",
    "face_recognition",
    "face",
    "custom_logic",
})

ALLOWED_CONDITIONS = frozenset({"run_only_if_person_detected"})

MAX_ROI_POLYGON_POINTS = 32

ALLOWED_EVENT_LABEL_MODES = frozenset({"any", "include", "exclude"})
MAX_EVENT_LABELS = 50
MAX_EVENT_LABEL_LEN = 128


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
                raise BadRequestException(detail=f"ai_config.roi_polygon[{i}] must be an object")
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
        x, y, w, h = (float(rect["x"]), float(rect["y"]), float(rect["w"]), float(rect["h"]))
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
        raise BadRequestException(detail="ai_config.schedule.days must be a list of strings")
        
    allowed_days = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
    for day in days_list:
        if day not in allowed_days:
            raise BadRequestException(detail=f"Invalid day in ai_config.schedule.days: {day}")

    for k in ("time_start", "time_end"):
        t_val = schedule[k]
        if not isinstance(t_val, str) or len(t_val) != 5 or ":" not in t_val:
            raise BadRequestException(detail=f"ai_config.schedule.{k} must be HH:MM format")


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
        if mtype.strip() not in ALLOWED_MODEL_TYPES:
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
        if csa is not None and csa != "" and (not isinstance(csa, str) or not csa.strip()):
            raise BadRequestException(
                detail=f"ai_config.models[{i}].crop_source_algorithm_code must be a non-empty string or omitted",
            )
        cf = raw.get("crop_fallback")
        if cf is not None and cf not in ("skip_step", "full_frame"):
            raise BadRequestException(
                detail=f"ai_config.models[{i}].crop_fallback must be 'skip_step' or 'full_frame'",
            )
