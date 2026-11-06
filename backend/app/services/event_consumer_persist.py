"""Persist helpers for the API event consumer (single + batch)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

import redis.asyncio as aioredis
from prometheus_client import Histogram

from app.models.vision import Pipeline
from app.schemas.event_envelope import validate_event_envelope
from app.schemas.event_schema import EventCreate
from app.services.event_consumer_notify import (
    notify_persisted_event,
    pipeline_notify_from_ai_config,
)

logger = logging.getLogger(__name__)

event_e2e_latency = Histogram(
    "ai_vision_event_e2e_latency_seconds",
    "Event detection (worker) → API delivery latency",
    ["event_type"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0],
)

_E2E_LATENCY_SANITY_CAP_SECONDS = 3600.0


def _observe_e2e_latency(event_data: dict[str, Any], event_type: str) -> None:
    """Record detection→delivery latency from the payload ``timestamp``.

    No-ops on a missing/unparseable timestamp, negative deltas (clock skew), or
    values past the sanity cap (backlog), so the metric only reflects real
    live-path latency."""
    ts = event_data.get("timestamp")
    if not ts:
        return
    try:
        t0 = datetime.fromisoformat(str(ts))
    except (ValueError, TypeError):
        return
    if t0.tzinfo is None:
        t0 = t0.replace(tzinfo=UTC)
    delta = (datetime.now(UTC) - t0).total_seconds()
    if delta < 0 or delta > _E2E_LATENCY_SANITY_CAP_SECONDS:
        return
    event_e2e_latency.labels(event_type=event_type or "detection").observe(delta)


def _optional_uuid(raw: object) -> UUID | None:
    if not raw:
        return None
    try:
        return UUID(str(raw))
    except (ValueError, TypeError):
        return None


def _event_trace_kwargs(
    event_data: dict[str, Any],
    pipeline: Pipeline | None,
) -> dict[str, Any]:
    ai_ver = event_data.get("ai_model_version_id")
    if not ai_ver and pipeline is not None and pipeline.active_ai_model_version_id:
        ai_ver = pipeline.active_ai_model_version_id
    sla_raw = event_data.get("sla_due_at")
    sla_due_at = None
    if isinstance(sla_raw, datetime):
        sla_due_at = sla_raw
    elif sla_raw:
        try:
            sla_due_at = datetime.fromisoformat(str(sla_raw).replace("Z", "+00:00"))
        except ValueError:
            sla_due_at = None
    return {
        "ai_model_version_id": _optional_uuid(ai_ver),
        "dedup_key": event_data.get("dedup_key"),
        "severity": str(event_data.get("severity") or "info")[:20],
        "assigned_to": _optional_uuid(event_data.get("assigned_to")),
        "sla_due_at": sla_due_at,
    }


async def _try_persist_and_notify(
    payload_str: str,
    redis_client: aioredis.Redis | None = None,
    *,
    skip_dedupe: bool = False,
    measure_latency: bool = True,
) -> Literal["skip", "ok", "fail"]:
    """Parse Redis payload, persist + notify. ``fail`` = DB persist ล้มเหลว (ควร DLQ)."""
    # Resolve helpers via event_consumer so tests can patch.object(ec, ...).
    from app.services import event_consumer as ec

    try:
        event_data: dict[str, Any] = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in event payload (DLQ or channel)")
        return "skip"

    ok, schema_err = validate_event_envelope(event_data)
    if not ok:
        logger.warning(
            "Event envelope failed schema validation (%s) — skipping", schema_err
        )
        return "skip"

    ingest_id = event_data.get("ingest_id")
    if not await ec._prepare_ingest_persist(
        redis_client, event_data, skip_dedupe=skip_dedupe
    ):
        return "ok"

    pipeline_id = event_data.get("pipeline_id")
    company_id = event_data.get("company_id")
    event_type = event_data.get("event_type", "detection")
    cam_raw = event_data.get("camera_id")

    if not pipeline_id or not company_id:
        logger.warning("Event missing pipeline_id or company_id, skipping")
        return "skip"

    if isinstance(event_type, str) and event_type.startswith("PIPELINE_"):
        return "skip"

    camera_id = None
    if cam_raw:
        try:
            camera_id = UUID(str(cam_raw))
        except (ValueError, TypeError):
            logger.warning("Invalid camera_id in event payload, ignoring")

    async with ec.AsyncSessionLocal() as db:
        try:
            pl = await db.get(Pipeline, UUID(str(pipeline_id)))
            trace = ec._event_trace_kwargs(event_data, pl)
            event_create = EventCreate(
                pipeline_id=UUID(pipeline_id),
                company_id=UUID(company_id),
                camera_id=camera_id,
                event_type=event_type,
                payload=event_data.get("payload"),
                snapshot_url=event_data.get("snapshot_url"),
                clip_url=event_data.get("clip_url"),
                confidence=event_data.get("confidence"),
                **trace,
            )
            saved_event = await ec.create_event(db, event_create)
            await db.commit()
            logger.info(
                "Event persisted: id=%s type=%s pipeline=%s",
                saved_event.id,
                event_type,
                pipeline_id,
            )
        except Exception:
            await db.rollback()
            logger.exception("Failed to persist event")
            await ec._release_ingest_slot(redis_client, ingest_id)
            return "fail"

        try:
            pipeline_notify = pipeline_notify_from_ai_config(
                pl.ai_config if pl else None
            )
            # Prefer patched notify_event on event_consumer when tests patch it.
            notify_fn = getattr(ec, "notify_event", None)
            if notify_fn is not None:
                await notify_fn(
                    db,
                    UUID(company_id),
                    event_type,
                    event_data,
                    pipeline_notify=pipeline_notify,
                    event_id=saved_event.id,
                )
                from app.services.integration_service import (
                    enqueue_scheduled_deliveries,
                    schedule_deliveries_for_event,
                )

                scheduled = await schedule_deliveries_for_event(db, event=saved_event)
                await enqueue_scheduled_deliveries(db, redis_client, scheduled)
            else:
                await notify_persisted_event(
                    db,
                    company_id=UUID(company_id),
                    event_type=event_type,
                    event_data=event_data,
                    pipeline_notify=pipeline_notify,
                    saved_event=saved_event,
                    redis_client=redis_client,
                )
            await db.commit()
            if measure_latency:
                ec._observe_e2e_latency(event_data, event_type)
        except Exception:
            logger.exception("Failed to send notification for event")

    await ec._mark_ingest_complete(redis_client, ingest_id)
    return "ok"


async def _try_persist_and_notify_batch(
    payload_strs: list[str], redis_client: aioredis.Redis
) -> None:
    from app.services import event_consumer as ec

    valid_events = []
    failed_payloads = []

    for raw in payload_strs:
        try:
            event_data = json.loads(raw)
            pipeline_id = event_data.get("pipeline_id")
            company_id = event_data.get("company_id")
            event_type = event_data.get("event_type", "detection")
            cam_raw = event_data.get("camera_id")

            if not pipeline_id or not company_id:
                continue

            if isinstance(event_type, str) and event_type.startswith("PIPELINE_"):
                continue

            if not await ec._prepare_ingest_persist(redis_client, event_data):
                continue

            camera_id = None
            if cam_raw:
                try:
                    camera_id = UUID(str(cam_raw))
                except (ValueError, TypeError):
                    pass

            event_create = EventCreate(
                pipeline_id=UUID(pipeline_id),
                company_id=UUID(company_id),
                camera_id=camera_id,
                event_type=event_type,
                payload=event_data.get("payload"),
                snapshot_url=event_data.get("snapshot_url"),
                clip_url=event_data.get("clip_url"),
                confidence=event_data.get("confidence"),
            )
            valid_events.append((raw, event_data, event_create))
        except Exception:
            failed_payloads.append(raw)

    if not valid_events:
        for f in failed_payloads:
            await ec._push_dlq(redis_client, f, 0)
        return

    from sqlalchemy import select

    from app.services.event_service import create_events_bulk

    async with ec.AsyncSessionLocal() as db:
        try:
            pipe_ids = list({e[2].pipeline_id for e in valid_events})
            stmt = select(Pipeline).where(Pipeline.id.in_(pipe_ids))
            pipelines = {p.id: p for p in (await db.execute(stmt)).scalars().all()}
            creates: list[EventCreate] = []
            for _raw, event_data, ec_row in valid_events:
                pl = pipelines.get(ec_row.pipeline_id)
                trace = ec._event_trace_kwargs(event_data, pl)
                creates.append(
                    EventCreate(
                        pipeline_id=ec_row.pipeline_id,
                        company_id=ec_row.company_id,
                        camera_id=ec_row.camera_id,
                        event_type=ec_row.event_type,
                        payload=ec_row.payload,
                        snapshot_url=ec_row.snapshot_url,
                        clip_url=ec_row.clip_url,
                        confidence=ec_row.confidence,
                        **trace,
                    )
                )
            saved_events = await create_events_bulk(db, creates)
            await db.commit()
            logger.info("Bulk persisted %d events", len(saved_events))

            pipe_configs = {
                pid: (p.ai_config if p else None) for pid, p in pipelines.items()
            }

            for (_raw, event_data, event_create), saved_event in zip(
                valid_events, saved_events, strict=True
            ):
                try:
                    ai_config = pipe_configs.get(event_create.pipeline_id)
                    pipeline_notify = pipeline_notify_from_ai_config(ai_config)
                    notify_fn = getattr(ec, "notify_event", None)
                    if notify_fn is not None:
                        await notify_fn(
                            db,
                            event_create.company_id,
                            event_create.event_type,
                            event_data,
                            pipeline_notify=pipeline_notify,
                            event_id=saved_event.id,
                        )
                        from app.services.integration_service import (
                            enqueue_scheduled_deliveries,
                            schedule_deliveries_for_event,
                        )

                        scheduled = await schedule_deliveries_for_event(
                            db, event=saved_event
                        )
                        await enqueue_scheduled_deliveries(db, redis_client, scheduled)
                    else:
                        await notify_persisted_event(
                            db,
                            company_id=event_create.company_id,
                            event_type=event_create.event_type,
                            event_data=event_data,
                            pipeline_notify=pipeline_notify,
                            saved_event=saved_event,
                            redis_client=redis_client,
                        )
                    ec._observe_e2e_latency(event_data, event_create.event_type)
                except Exception:
                    logger.exception("Failed to send notification for event in bulk")
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Failed to persist bulk events")
            for _raw, event_data, _ in valid_events:
                await ec._release_ingest_slot(redis_client, event_data.get("ingest_id"))
            for raw, _, _ in valid_events:
                await ec._push_dlq(redis_client, raw, 0)
            for f in failed_payloads:
                await ec._push_dlq(redis_client, f, 0)
            return

    for _raw, event_data, _ in valid_events:
        await ec._mark_ingest_complete(redis_client, event_data.get("ingest_id"))

    for f in failed_payloads:
        await ec._push_dlq(redis_client, f, 0)
