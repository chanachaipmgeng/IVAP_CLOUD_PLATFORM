import json
from collections.abc import AsyncIterator

import redis.asyncio as aioredis


EXPORT_QUEUE_KEY = "ai_vision:export_queue"
INTEGRATION_DELIVERY_QUEUE_KEY = "ai_vision:integration_delivery_queue"
INTEGRATION_BATCH_QUEUE_PREFIX = "ai_vision:integration_batch:"
INTEGRATION_BATCH_SINCE_PREFIX = "ai_vision:integration_batch_since:"
INTEGRATION_BATCH_ACTIVE_SET = "ai_vision:integration_batch_active"
INTEGRATION_BATCH_FLUSH_QUEUE = "ai_vision:integration_batch_flush"
TASK_QUEUE_KEY = "ai_vision:task_queue"
STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
STREAM_META_CHANNEL_PREFIX = "ai_vision:stream_meta:"
PREVIEW_STREAM_PREFIX = "ai_vision:stream:preview:"
CAMERA_PREVIEW_META_PREFIX = "ai_vision:camera_preview_meta:"
PREVIEW_LATEST_PREFIX = "ai_vision:camera_preview_latest:"
PREVIEW_LATEST_TTL_SECONDS = 60
BROWSER_FEED_META_PREFIX = "ai_vision:browser_feed_meta:"
BROWSER_INGEST_QUEUE_PREFIX = "ai_vision:browser_ingest:"
BROWSER_INGEST_MAX_FRAMES = 32
BROWSER_FEED_META_TTL_SECONDS = 86400
EVENT_CHANNEL = "ai_vision:events"
PIPELINE_STATUS_CHANNEL = "ai_vision:pipeline_status_updates"
TRAINING_LOG_CHANNEL = "ai_vision:training_log"


def camera_preview_stream_channel(session_id: str) -> str:
    return f"{PREVIEW_STREAM_PREFIX}{session_id}"


def camera_preview_latest_key(session_id: str) -> str:
    return f"{PREVIEW_LATEST_PREFIX}{session_id}"


def browser_feed_meta_key(feed_id: str) -> str:
    return f"{BROWSER_FEED_META_PREFIX}{feed_id}"


def browser_ingest_queue_key(feed_id: str) -> str:
    return f"{BROWSER_INGEST_QUEUE_PREFIX}{feed_id}"


class RedisService:
    def __init__(self, client: aioredis.Redis):
        self._client = client

    # ── Task Queue (Worker jobs) ──

    async def enqueue_task(self, payload: str) -> None:
        await self._client.rpush(TASK_QUEUE_KEY, payload)

    async def enqueue_export_job(self, job_id: str) -> None:
        await self._client.rpush(EXPORT_QUEUE_KEY, job_id)

    async def enqueue_integration_delivery(self, delivery_id: str) -> None:
        await self._client.rpush(INTEGRATION_DELIVERY_QUEUE_KEY, delivery_id)

    async def stage_integration_batch(self, endpoint_id: str, delivery_id: str) -> None:
        batch_key = f"{INTEGRATION_BATCH_QUEUE_PREFIX}{endpoint_id}"
        since_key = f"{INTEGRATION_BATCH_SINCE_PREFIX}{endpoint_id}"
        length = await self._client.rpush(batch_key, delivery_id)
        if length == 1:
            await self._client.set(since_key, str(__import__("time").time()))
        await self._client.sadd(INTEGRATION_BATCH_ACTIVE_SET, endpoint_id)
        await self._client.rpush(INTEGRATION_BATCH_FLUSH_QUEUE, endpoint_id)

    async def dequeue_integration_batch_flush(self, timeout: int = 1) -> str | None:
        result = await self._client.blpop(INTEGRATION_BATCH_FLUSH_QUEUE, timeout=timeout)
        if result is None:
            return None
        _, raw = result
        return raw.decode() if isinstance(raw, bytes) else str(raw)

    async def dequeue_task(self, timeout: int = 0) -> str | None:
        result = await self._client.blpop(TASK_QUEUE_KEY, timeout=timeout)
        if result:
            return result[1].decode() if isinstance(result[1], bytes) else result[1]
        return None

    # ── Video Frame Pub/Sub ──

    async def publish_frame(self, pipeline_id: str, frame_data: bytes) -> None:
        channel = f"{STREAM_CHANNEL_PREFIX}{pipeline_id}"
        await self._client.publish(channel, frame_data)

    async def subscribe_stream(self, pipeline_id: str) -> AsyncIterator[bytes]:
        channel = f"{STREAM_CHANNEL_PREFIX}{pipeline_id}"
        pubsub = self._client.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield message["data"]
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    async def subscribe_camera_preview(self, session_id: str) -> AsyncIterator[bytes]:
        channel = camera_preview_stream_channel(session_id)
        pubsub = self._client.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield message["data"]
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    # ── Detection metadata Pub/Sub (smooth client-rendered bbox overlay) ──

    async def publish_stream_meta(self, pipeline_id: str, meta_json: str) -> None:
        channel = f"{STREAM_META_CHANNEL_PREFIX}{pipeline_id}"
        await self._client.publish(channel, meta_json)

    async def subscribe_stream_meta(self, pipeline_id: str) -> AsyncIterator[str]:
        channel = f"{STREAM_META_CHANNEL_PREFIX}{pipeline_id}"
        pubsub = self._client.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    yield data.decode() if isinstance(data, bytes) else data
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    # ── Event Notifications Pub/Sub ──

    async def publish_event(self, event_data: str) -> None:
        await self._client.publish(EVENT_CHANNEL, event_data)

    async def subscribe_events(self) -> AsyncIterator[str]:
        pubsub = self._client.pubsub()
        await pubsub.subscribe(EVENT_CHANNEL)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    yield data.decode() if isinstance(data, bytes) else data
        finally:
            await pubsub.unsubscribe(EVENT_CHANNEL)
            await pubsub.close()

    async def subscribe_pipeline_status(self) -> AsyncIterator[str]:
        pubsub = self._client.pubsub()
        await pubsub.subscribe(PIPELINE_STATUS_CHANNEL)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    yield data.decode() if isinstance(data, bytes) else data
        finally:
            await pubsub.unsubscribe(PIPELINE_STATUS_CHANNEL)
            await pubsub.close()

    async def subscribe_training_log(self) -> AsyncIterator[str]:
        """Phase 2.2 — live training events (epoch progress, completed, failed)."""
        pubsub = self._client.pubsub()
        await pubsub.subscribe(TRAINING_LOG_CHANNEL)
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    yield data.decode() if isinstance(data, bytes) else data
        finally:
            await pubsub.unsubscribe(TRAINING_LOG_CHANNEL)
            await pubsub.close()

    # ── Pipeline Status Cache ──

    async def set_pipeline_status(self, pipeline_id: str, status: str) -> None:
        key = f"ai_vision:pipeline_status:{pipeline_id}"
        await self._client.set(key, status, ex=300)

    async def get_pipeline_status(self, pipeline_id: str) -> str | None:
        key = f"ai_vision:pipeline_status:{pipeline_id}"
        result = await self._client.get(key)
        if result:
            return result.decode() if isinstance(result, bytes) else result
        return None

    # ── Browser camera ingest (phone / webcam → API WS → Redis list → worker) ──

    async def set_browser_feed_meta(
        self, feed_id: str, company_id: str, camera_id: str
    ) -> None:
        key = browser_feed_meta_key(feed_id)
        await self._client.set(
            key,
            json.dumps({"company_id": company_id, "camera_id": camera_id}),
            ex=BROWSER_FEED_META_TTL_SECONDS,
        )

    async def refresh_browser_feed_meta_ttl(self, feed_id: str) -> None:
        await self._client.expire(
            browser_feed_meta_key(feed_id), BROWSER_FEED_META_TTL_SECONDS
        )

    async def get_browser_feed_meta(self, feed_id: str) -> dict | None:
        raw = await self._client.get(browser_feed_meta_key(feed_id))
        if raw is None:
            return None
        text = raw.decode() if isinstance(raw, bytes) else raw
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    async def delete_browser_feed_meta(self, feed_id: str) -> None:
        await self._client.delete(browser_feed_meta_key(feed_id))
        await self._client.delete(browser_ingest_queue_key(feed_id))

    async def push_browser_ingest_jpeg(self, feed_id: str, jpeg_bytes: bytes) -> None:
        q = browser_ingest_queue_key(feed_id)
        await self._client.lpush(q, jpeg_bytes)
        await self._client.ltrim(q, 0, BROWSER_INGEST_MAX_FRAMES - 1)
