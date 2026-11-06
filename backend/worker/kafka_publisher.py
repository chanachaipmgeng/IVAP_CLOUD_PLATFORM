"""Worker-side Kafka publisher (Phase 5 plan) — mirror Redis publish to Kafka.

Worker process ใช้ asyncio loop ตัวเอง (ไม่ใช่ FastAPI lifespan) จึงมี singleton
producer แยกต่างหากจาก ``app.services.kafka_broker`` (ซึ่งอาศัย app event loop).

Behavior:
    * ENABLE_KAFKA_BROKER=0 (default) → no-op (Redis Pub/Sub ต่อตามเดิม)
    * ENABLE_KAFKA_BROKER=1 + aiokafka พร้อม → publish คู่กับ Redis
    * Kafka publish fail → log warning + continue (ไม่ block stream)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


TOPIC_EVENTS = os.environ.get("KAFKA_TOPIC_EVENTS", "ai_vision.events")
TOPIC_PIPELINE_STATUS = os.environ.get(
    "KAFKA_TOPIC_PIPELINE_STATUS", "ai_vision.pipeline_status"
)


def is_enabled() -> bool:
    return os.environ.get("ENABLE_KAFKA_BROKER", "0") == "1"


_producer: Any = None
_producer_lock = asyncio.Lock()


async def _get_producer() -> Any:
    global _producer
    if not is_enabled():
        return None
    if _producer is not None:
        return _producer
    async with _producer_lock:
        if _producer is not None:
            return _producer
        try:
            from aiokafka import AIOKafkaProducer  # type: ignore
        except Exception as e:
            logger.warning(
                "aiokafka not installed: %s — disable worker Kafka publisher", e
            )
            return None
        try:
            p = AIOKafkaProducer(
                bootstrap_servers=os.environ.get(
                    "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"
                ),
                value_serializer=lambda v: (
                    v if isinstance(v, bytes) else json.dumps(v).encode("utf-8")
                ),
                acks="1",  # low-latency; Redis path ยังเป็น durable backup
                linger_ms=20,
            )
            await p.start()
            _producer = p
            logger.info("Worker Kafka producer started")
        except Exception:
            logger.exception("Worker Kafka producer start failed — disable")
            return None
    return _producer


async def publish_event(payload: dict[str, Any] | str) -> None:
    producer = await _get_producer()
    if producer is None:
        return
    try:
        await producer.send_and_wait(
            TOPIC_EVENTS,
            value=payload if isinstance(payload, (dict, list, bytes)) else str(payload),
        )
    except Exception:
        logger.exception("Kafka event publish failed")


async def publish_pipeline_status(payload: dict[str, Any] | str) -> None:
    producer = await _get_producer()
    if producer is None:
        return
    try:
        await producer.send_and_wait(
            TOPIC_PIPELINE_STATUS,
            value=payload if isinstance(payload, (dict, list, bytes)) else str(payload),
        )
    except Exception:
        logger.exception("Kafka pipeline-status publish failed")


async def stop() -> None:
    global _producer
    if _producer is None:
        return
    try:
        await _producer.stop()
    except Exception:
        logger.exception("Worker Kafka producer stop failed")
    _producer = None
