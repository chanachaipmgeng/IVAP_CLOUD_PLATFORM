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


def validate_pipeline_ai_config(ai_config: dict[str, Any] | None) -> None:
    """
    Raise ``BadRequestException`` if ``ai_config`` is structurally invalid.

    Empty or missing ``models`` is allowed (single-model pipeline uses ``model_id`` only).
    """
    if not ai_config:
        return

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
