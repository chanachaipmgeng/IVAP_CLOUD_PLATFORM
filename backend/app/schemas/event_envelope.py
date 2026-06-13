"""Lightweight schema validation for the event envelope (Phase G3, light step).

The worker publishes events to the ``ai_vision:events`` channel / Kafka
``ai_vision.events`` as a JSON object. This validates that envelope at ingest so
malformed producers are caught + skipped (logged) instead of writing junk rows or
crashing the consumer. Dependency-free (no jsonschema / Schema Registry yet) —
a declarative field spec + a small fail-soft validator returning ``(ok, error)``.

Required mirrors what ``event_consumer`` already hard-requires (pipeline_id +
company_id). The rest are type-checked when present.
"""

from __future__ import annotations

from typing import Any

# field -> accepted python types (after JSON decode). Required fields must be
# present and non-empty.
_REQUIRED: dict[str, tuple[type, ...]] = {
    "pipeline_id": (str,),
    "company_id": (str,),
}

_OPTIONAL: dict[str, tuple[type, ...]] = {
    "event_type": (str,),
    "camera_id": (str,),
    "confidence": (int, float),
    "snapshot_url": (str,),
    "clip_url": (str,),
    "severity": (str,),
    "dedup_key": (str,),
    "ingest_id": (str,),
    "assigned_to": (str,),
    "ai_model_version_id": (str,),
    "sla_due_at": (str,),
    "payload": (dict, list),
}


def validate_event_envelope(evt: Any) -> tuple[bool, str | None]:
    """Return ``(is_valid, error_message)``. Never raises."""
    if not isinstance(evt, dict):
        return False, "event envelope must be a JSON object"

    for key, types in _REQUIRED.items():
        if key not in evt or evt[key] in (None, ""):
            return False, f"missing required field '{key}'"
        if not isinstance(evt[key], types):
            return False, f"field '{key}' must be {_names(types)}"

    for key, types in _OPTIONAL.items():
        if key in evt and evt[key] is not None and not isinstance(evt[key], types):
            return False, f"field '{key}' must be {_names(types)}"

    return True, None


def _names(types: tuple[type, ...]) -> str:
    return " or ".join(t.__name__ for t in types)
