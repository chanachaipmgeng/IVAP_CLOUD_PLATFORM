"""Load outbound webhook templates from JSON files."""

from __future__ import annotations

import json
import os

TEMPLATES_DIR = os.path.join(
    os.path.dirname(__file__), "..", "data", "integration_templates"
)

_TEMPLATE_ORDER = (
    "attendance",
    "gate_open",
    "blacklist",
    "people_count",
    "box_count",
)


def list_integration_templates() -> list[dict]:
    if not os.path.isdir(TEMPLATES_DIR):
        return []
    by_code: dict[str, dict] = {}
    for filename in os.listdir(TEMPLATES_DIR):
        if not filename.endswith(".json"):
            continue
        filepath = os.path.join(TEMPLATES_DIR, filename)
        try:
            with open(filepath, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        code = str(data.get("code") or "").strip()
        if not code:
            continue
        by_code[code] = {
            "code": code,
            "name": str(data.get("name") or code),
            "description": str(data.get("description") or ""),
            "event_filter": data.get("event_filter")
            if isinstance(data.get("event_filter"), dict)
            else {},
            "payload_mode": str(data.get("payload_mode") or "mapped_v1"),
            "mapping_profile": data.get("mapping_profile")
            if isinstance(data.get("mapping_profile"), dict)
            else {},
        }
    ordered = [by_code[code] for code in _TEMPLATE_ORDER if code in by_code]
    extras = [row for code, row in by_code.items() if code not in _TEMPLATE_ORDER]
    extras.sort(key=lambda row: row["code"])
    return ordered + extras
