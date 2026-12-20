"""Flatten event detections into mappable facts for outbound templates."""

from __future__ import annotations

from typing import Any

_FACE_CODES = frozenset({"insightface", "face_recognition", "face"})
_SMOKING_LABELS = frozenset({"smoking", "cigarette"})
_SMOKING_CODES = frozenset({"smoking", "smoking_identity"})
_PLATE_LABELS = frozenset({"license_plate", "licence_plate", "plate"})
_PLATE_CODES = frozenset({"license_plate", "plate_recognition"})
_PLATE_KEYS = ("plate", "text", "plate_text", "license_plate")


def _detections(payload: object) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    raw = payload.get("detections")
    if not isinstance(raw, list):
        return []
    return [row for row in raw if isinstance(row, dict)]


def _text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _int_or_none(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def is_face_detection(det: dict[str, Any]) -> bool:
    label = str(det.get("label") or "")
    code = str(det.get("algorithm_code") or "")
    return label == "face" or label.startswith("face:") or code in _FACE_CODES


def is_smoking_detection(det: dict[str, Any]) -> bool:
    label = str(det.get("label") or "").strip().lower()
    code = str(det.get("algorithm_code") or "").strip().lower()
    return label in _SMOKING_LABELS or code in _SMOKING_CODES


def _person_from(det: dict[str, Any]) -> tuple[str | None, str | None]:
    return _text(det.get("matched_user_id")), _text(det.get("matched_user"))


def _plate_from(det: dict[str, Any]) -> str | None:
    for key in _PLATE_KEYS:
        value = _text(det.get(key))
        if value:
            return value
    label = _text(det.get("label"))
    code = str(det.get("algorithm_code") or "").strip().lower()
    if not label:
        return None
    if label.casefold() in _PLATE_LABELS or code in _PLATE_CODES:
        return label
    return None


def extract_event_facts(payload: object) -> dict[str, Any]:
    """Return flat facts a mapped webhook can read without indexing detections."""
    detections = _detections(payload)
    labels: list[str] = []
    seen: set[str] = set()
    person_id: str | None = None
    person_name: str | None = None
    known = False
    saw_identity = False
    plate: str | None = None
    count_in: int | None = None
    count_out: int | None = None
    count_total: int | None = None
    box_count = 0

    for det in detections:
        label = _text(det.get("label"))
        if label and label.casefold() not in seen:
            seen.add(label.casefold())
            labels.append(label)
        if str(label or "").strip().casefold() == "box":
            box_count += 1

        code = str(det.get("algorithm_code") or "").strip()
        if code == "people_counting" or str(label or "") == "people_counting":
            count_in = _int_or_none(det.get("count_in"))
            count_out = _int_or_none(det.get("count_out"))
            count_total = _int_or_none(det.get("count_total"))
            if count_total is None and count_in is not None and count_out is not None:
                count_total = count_in + count_out

        if plate is None:
            plate = _plate_from(det)

        if not (is_face_detection(det) or is_smoking_detection(det)):
            continue
        saw_identity = True
        if known:
            continue
        matched_id, matched_name = _person_from(det)
        if matched_id or matched_name:
            person_id = matched_id
            person_name = matched_name
            known = True

    if saw_identity and not known:
        person_name = "Unknown"

    reason: str | None = None
    if known:
        reason = "matched"
    elif saw_identity:
        reason = "unknown"

    return {
        "person_id": person_id,
        "person_name": person_name,
        "known": known,
        "reason": reason,
        "plate": plate,
        "count_in": count_in,
        "count_out": count_out,
        "count_total": count_total,
        "box_count": box_count,
        "labels": labels,
    }


def facts_match_filter(filter_cfg: dict[str, Any], facts: dict[str, Any]) -> bool:
    """Apply identity, person_ids, and min_box_count. Missing keys do not filter."""
    identity = str(filter_cfg.get("identity") or "").strip().lower()
    person_ids_raw = filter_cfg.get("person_ids")
    person_ids = (
        {str(v).strip() for v in person_ids_raw if str(v).strip()}
        if isinstance(person_ids_raw, list)
        else set()
    )
    known = bool(facts.get("known"))
    person_id = str(facts.get("person_id") or "").strip()

    identity_ok = True
    if identity == "known":
        identity_ok = known
    elif identity == "unknown":
        identity_ok = not known

    person_ok = (not person_ids) or person_id in person_ids

    # Blacklist: unknown faces, or a known id the user listed.
    if identity == "unknown" and person_ids:
        if not (identity_ok or person_ok):
            return False
    else:
        if identity in {"known", "unknown"} and not identity_ok:
            return False
        if person_ids and not person_ok:
            return False

    if "min_box_count" in filter_cfg and filter_cfg.get("min_box_count") is not None:
        try:
            minimum = int(filter_cfg.get("min_box_count"))
        except (TypeError, ValueError):
            minimum = 0
        if int(facts.get("box_count") or 0) < minimum:
            return False
    return True
