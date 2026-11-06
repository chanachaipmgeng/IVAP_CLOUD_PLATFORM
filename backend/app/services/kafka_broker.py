"""Kafka durable broker wrapper (Phase 5 plan).

ออกแบบให้ทดแทน Redis Pub/Sub สำหรับ topic หลัก:
  * ``ai_vision.events``         — detection events
  * ``ai_vision.pipeline_status`` — pipeline lifecycle
  * ``ai_vision.events_dlq``      — dead-letter queue

Feature flag:
    ENABLE_KAFKA_BROKER=1
    KAFKA_BOOTSTRAP_SERVERS=kafka:9092

ถ้า ``aiokafka`` ไม่ติดตั้ง / ปิด flag → ทุกฟังก์ชันคืน ``None`` หรือ ``False`` —
caller จะ fallback ไปยัง Redis Pub/Sub เดิม (โดย try-except + log).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from typing import Any

logger = logging.getLogger(__name__)


TOPIC_EVENTS = os.environ.get("KAFKA_TOPIC_EVENTS", "ai_vision.events")
TOPIC_PIPELINE_STATUS = os.environ.get(
    "KAFKA_TOPIC_PIPELINE_STATUS", "ai_vision.pipeline_status"
)
TOPIC_EVENTS_DLQ = os.environ.get("KAFKA_TOPIC_EVENTS_DLQ", "ai_vision.events_dlq")


def is_enabled() -> bool:
    return os.environ.get("ENABLE_KAFKA_BROKER", "0") == "1"


def _bootstrap() -> str:
    return os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")


_producer_singleton: Any = None
_producer_lock = asyncio.Lock()


async def get_producer() -> Any:
    """คืน AIOKafkaProducer singleton หรือ None ถ้าไม่พร้อม / ปิด flag."""
    global _producer_singleton
    if not is_enabled():
        return None
    if _producer_singleton is not None:
        return _producer_singleton
    async with _producer_lock:
        if _producer_singleton is not None:
            return _producer_singleton
        try:
            from aiokafka import AIOKafkaProducer  # type: ignore
        except Exception as e:
            logger.warning("aiokafka not installed: %s — disable Kafka", e)
            return None
        try:
            p = AIOKafkaProducer(
                bootstrap_servers=_bootstrap(),
                value_serializer=lambda v: (
                    v if isinstance(v, bytes) else json.dumps(v).encode("utf-8")
                ),
                acks="all",
                enable_idempotence=True,
                linger_ms=20,
            )
            await p.start()
            _producer_singleton = p
            logger.info("Kafka producer started (bootstrap=%s)", _bootstrap())
        except Exception:
            logger.exception("Kafka producer start failed — fallback")
            return None
    return _producer_singleton


async def close_producer() -> None:
    global _producer_singleton
    if _producer_singleton is None:
        return
    try:
        await _producer_singleton.stop()
    except Exception:
        logger.exception("Kafka producer stop failed")
    _producer_singleton = None


async def publish(topic: str, payload: Any, *, key: str | None = None) -> bool:
    """Publish payload to Kafka topic. คืน True เมื่อสำเร็จ.

    ใช้ใน worker เป็นทางเลือก: ``await kafka_broker.publish(TOPIC_EVENTS, event)``;
    caller ควร fallback ไปยัง ``redis.publish`` หากคืน False.
    """
    producer = await get_producer()
    if producer is None:
        return False
    try:
        await producer.send_and_wait(
            topic,
            value=payload if isinstance(payload, (bytes, dict, list)) else str(payload),
            key=key.encode("utf-8") if key else None,
        )
        return True
    except Exception:
        logger.exception("Kafka publish failed (topic=%s)", topic)
        return False


async def consume(
    topic: str,
    *,
    group_id: str,
    auto_offset_reset: str = "earliest",
) -> AsyncIterator[tuple[str | None, Any]]:
    """Async iterator yielding ``(key, value_json_dict)``.

    ใช้แทน ``redis.pubsub().subscribe(...)``. Caller commit offset เองหลัง persist
    เพื่อ at-least-once semantics:

        async for key, value in kafka_broker.consume(TOPIC_EVENTS, group_id="event_consumer"):
            await persist(value)
            await consumer.commit()  # ถ้าใช้ raw consumer
    """
    if not is_enabled():
        return
    try:
        from aiokafka import AIOKafkaConsumer  # type: ignore
    except Exception:
        logger.info("aiokafka not installed — skip consume")
        return

    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=_bootstrap(),
        group_id=group_id,
        auto_offset_reset=auto_offset_reset,
        enable_auto_commit=False,
        value_deserializer=lambda b: _safe_json_decode(b),
    )
    await consumer.start()
    try:
        async for msg in consumer:
            yield (msg.key.decode("utf-8") if msg.key else None, msg.value)
            await consumer.commit()
    finally:
        await consumer.stop()


def _safe_json_decode(b: bytes) -> Any:
    try:
        return json.loads(b.decode("utf-8"))
    except Exception:
        return b
