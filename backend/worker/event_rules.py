"""Post-cascade event rules: smoking identity and event type selection."""

from __future__ import annotations

from typing import Any

_SMOKING_LABELS = frozenset({"smoking", "cigarette"})
_FACE_CODES = frozenset({"insightface", "face_recognition", "face"})


def _bbox_center(bbox: object) -> tuple[float, float] | None:
    if not isinstance(bbox, (list, tuple)) or len(bbox) < 4:
        return None
    x1, y1, x2, y2 = (float(v) for v in bbox[:4])
    return ((x1 + x2) * 0.5, (y1 + y2) * 0.5)


def is_face_detection(det: dict[str, Any]) -> bool:
    label = str(det.get("label") or "")
    code = str(det.get("algorithm_code") or "")
    return label == "face" or label.startswith("face:") or code in _FACE_CODES


def is_smoking_detection(det: dict[str, Any]) -> bool:
    label = str(det.get("label") or "").strip().lower()
    code = str(det.get("algorithm_code") or "").strip().lower()
    return label in _SMOKING_LABELS or code in {"smoking", "smoking_identity"}


def cascade_has_algorithm(ai_config: dict[str, Any] | None, code: str) -> bool:
    models = (ai_config or {}).get("models")
    if not isinstance(models, list):
        return False
    return any(
        isinstance(row, dict) and str(row.get("algorithm_code") or "") == code
        for row in models
    )


def associate_smoking_identity(
    detections: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach the nearest matched face in the same frame to each smoking detection."""
    faces = [d for d in detections if is_face_detection(d)]
    for det in detections:
        if not is_smoking_detection(det):
            continue
        center = _bbox_center(det.get("bbox"))
        best: dict[str, Any] | None = None
        best_dist = float("inf")
        if center is not None:
            for face in faces:
                face_center = _bbox_center(face.get("bbox"))
                if face_center is None:
                    continue
                dist = (center[0] - face_center[0]) ** 2 + (
                    center[1] - face_center[1]
                ) ** 2
                if dist < best_dist:
                    best_dist = dist
                    best = face
        if best is None:
            det["matched_user"] = None
            det["matched_user_id"] = None
            det["identity"] = "Unknown"
            continue
        name = best.get("matched_user")
        user_id = best.get("matched_user_id")
        if name:
            det["matched_user"] = name
            det["matched_user_id"] = user_id
            det["identity"] = str(name)
        else:
            det["matched_user"] = None
            det["matched_user_id"] = None
            det["identity"] = "Unknown"
    return detections


def resolve_pipeline_event_type(
    last_dets: list[dict[str, Any]],
    triggering: list[dict[str, Any]],
    model_type: str,
    derive_non_face,
) -> str:
    """Choose event_type. Smoking and people-count beat a co-occurring face match."""
    pool = triggering or last_dets
    if any(str(d.get("algorithm_code") or "") == "people_counting" for d in pool):
        return "count_updated"
    if any(is_smoking_detection(d) for d in pool):
        return "smoking_detected"
    has_face = any(is_face_detection(d) for d in last_dets)
    if has_face:
        return "face_recognition"
    return derive_non_face(triggering or last_dets, model_type)


def event_cooldown_key(det: dict[str, Any]) -> str:
    label = str(det.get("label") or "event").strip() or "event"
    if label.startswith("face"):
        return f"face:{det.get('matched_user_id') or 'unknown'}"
    if is_smoking_detection(det) and (
        det.get("matched_user_id") is not None or det.get("identity")
    ):
        return f"smoking:{det.get('matched_user_id') or 'unknown'}"
    return f"label:{label}"
