"""Event-envelope schema validation (Phase G3).

Single source of truth = ``event-envelope.schema.json`` (a JSON Schema, also the
artifact registered with the Confluent Schema Registry — see
``app/services/schema_registry.py``). The worker publishes events to the
``ai_vision:events`` Redis channel / Kafka ``ai_vision.events`` as JSON; this
validates that envelope at ingest so malformed producers are logged + skipped
instead of writing junk rows or crashing the consumer.

Fail-soft: ``validate_event_envelope`` returns ``(ok, error)`` and never raises.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

_SCHEMA_PATH = Path(__file__).with_name("event-envelope.schema.json")


def event_schema_json() -> str:
    """Raw schema text (for Schema Registry registration)."""
    return _SCHEMA_PATH.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = json.loads(event_schema_json())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate_event_envelope(evt: Any) -> tuple[bool, str | None]:
    """Return ``(is_valid, error_message)`` against the event-envelope schema."""
    errors = sorted(_validator().iter_errors(evt), key=lambda e: list(e.path))
    if errors:
        e = errors[0]
        loc = ".".join(str(p) for p in e.path) or "(root)"
        return False, f"{loc}: {e.message}"
    return True, None
