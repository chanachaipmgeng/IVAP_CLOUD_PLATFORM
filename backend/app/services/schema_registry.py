"""Confluent Schema Registry integration (Phase G3).

Registers the event-envelope JSON Schema with the Schema Registry via its REST
API so the schema is centrally versioned and compatibility-checked across
producers/consumers. JSON wire format is unchanged (we don't switch to Avro
binary — that would break the Redis pub/sub path and the existing JSON
consumer); SR is used here as the schema *authority*.

Opt-in + fail-soft: no-op unless ``SCHEMA_REGISTRY_URL`` is set, and never raises
into startup. Subject defaults to ``ai_vision.events-value`` (TopicNameStrategy).
"""

from __future__ import annotations

import logging
import os

import httpx

from app.schemas.event_envelope import event_schema_json

logger = logging.getLogger(__name__)

_CONTENT_TYPE = "application/vnd.schemaregistry.v1+json"


def _registry_url() -> str | None:
    return (os.environ.get("SCHEMA_REGISTRY_URL") or "").strip() or None


def _subject() -> str:
    return os.environ.get("SCHEMA_REGISTRY_SUBJECT", "ai_vision.events-value")


async def register_event_schema() -> bool:
    """Register/upsert the event-envelope schema. Returns True on success.

    Idempotent: SR de-dupes identical schemas and returns the existing id.
    """
    url = _registry_url()
    if not url:
        return False
    subject = _subject()
    body = {"schemaType": "JSON", "schema": event_schema_json()}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{url.rstrip('/')}/subjects/{subject}/versions",
                json=body,
                headers={"Content-Type": _CONTENT_TYPE},
            )
        if resp.status_code < 300:
            logger.info(
                "Registered event schema with Schema Registry (subject=%s, id=%s)",
                subject,
                resp.json().get("id"),
            )
            return True
        logger.warning(
            "Schema Registry registration failed (%s): %s",
            resp.status_code,
            resp.text[:300],
        )
    except Exception:
        logger.warning(
            "Schema Registry unreachable — skipping registration (subject=%s)",
            subject,
            exc_info=True,
        )
    return False
