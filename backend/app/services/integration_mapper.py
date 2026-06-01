"""Mapping transforms, redaction, and batch envelope helpers (Phase 4)."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from uuid import uuid4

from app.models.integration import IntegrationEndpoint


def _get_path(obj: dict, path: str):
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _set_path(obj: dict, path: str, value) -> None:
    parts = [p for p in path.split(".") if p]
    if not parts:
        return
    cur = obj
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _delete_path(obj: dict, path: str) -> None:
    parts = [p for p in path.split(".") if p]
    if not parts:
        return
    cur = obj
    for part in parts[:-1]:
        if not isinstance(cur, dict) or part not in cur:
            return
        cur = cur[part]
    if isinstance(cur, dict):
        cur.pop(parts[-1], None)


def sanitize_canonical_payload(
    canonical_payload: dict,
    mapping_profile: dict | None,
) -> dict:
    """Apply ``redact_paths`` from mapping profile before outbound mapping."""
    if not isinstance(mapping_profile, dict):
        return canonical_payload
    redact_paths = mapping_profile.get("redact_paths")
    if not isinstance(redact_paths, list) or not redact_paths:
        return canonical_payload
    out = copy.deepcopy(canonical_payload)
    for raw_path in redact_paths:
        path = str(raw_path or "").strip()
        if path:
            _delete_path(out, path)
    return out


def effective_field_map(mapping_profile: dict | None) -> dict[str, object]:
    """Merge ``field_map`` and ``computed_fields`` for mapping engine."""
    if not isinstance(mapping_profile, dict):
        return {}
    merged: dict[str, object] = {}
    field_map = mapping_profile.get("field_map")
    if isinstance(field_map, dict):
        merged.update(field_map)
    computed = mapping_profile.get("computed_fields")
    if isinstance(computed, dict):
        merged.update(computed)
    return merged


def resolve_mapping_value(canonical_payload: dict, source_spec):
    if isinstance(source_spec, str):
        return _get_path(canonical_payload, source_spec)
    if not isinstance(source_spec, dict):
        return None
    if "const" in source_spec:
        return source_spec.get("const")
    if "from" in source_spec:
        value = _get_path(canonical_payload, str(source_spec.get("from")))
        if value is None and "default" in source_spec:
            return source_spec.get("default")
        return value
    if "first_of" in source_spec and isinstance(source_spec.get("first_of"), list):
        for path in source_spec.get("first_of"):
            value = _get_path(canonical_payload, str(path))
            if value is not None:
                return value
        return source_spec.get("default")
    if "concat" in source_spec and isinstance(source_spec.get("concat"), list):
        parts = []
        for part in source_spec.get("concat"):
            resolved = resolve_mapping_value(canonical_payload, part)
            if resolved is None:
                continue
            parts.append(str(resolved))
        return "".join(parts)
    if source_spec.get("op") == "now_iso":
        return datetime.now(timezone.utc).isoformat()
    return source_spec.get("default")


def apply_mapping_profile(canonical_payload: dict, mapping_profile: dict | None) -> dict:
    """Map canonical payload to outbound payload using field_map + computed_fields."""
    sanitized = sanitize_canonical_payload(canonical_payload, mapping_profile)
    field_map = effective_field_map(mapping_profile)
    if not field_map:
        return sanitized
    out: dict = {}
    for target_path, source_spec in field_map.items():
        value = resolve_mapping_value(sanitized, source_spec)
        _set_path(out, str(target_path), value)
    return out


def build_batch_envelope(
    event_payloads: list[dict],
    endpoint: IntegrationEndpoint,
    *,
    batch_id: str | None = None,
) -> dict:
    """Wrap multiple mapped event payloads for batch HTTP delivery."""
    contract = (getattr(endpoint, "contract_version", None) or "1").strip() or "1"
    return {
        "contract_version": contract,
        "batch_id": batch_id or str(uuid4()),
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "event_count": len(event_payloads),
        "events": event_payloads,
    }


def wrap_outbound_for_mode(outbound: dict, endpoint: IntegrationEndpoint) -> dict:
    """Apply ``batch_array_v1`` single-event array wrapper when configured."""
    mode = (endpoint.payload_mode or "canonical_v1").strip().lower()
    if mode == "batch_array_v1":
        return build_batch_envelope([outbound], endpoint)
    return outbound
