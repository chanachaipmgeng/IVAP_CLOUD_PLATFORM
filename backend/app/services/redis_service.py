from collections.abc import AsyncIterator

import redis.asyncio as aioredis


TASK_QUEUE_KEY = "ai_vision:task_queue"
STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
PREVIEW_STREAM_PREFIX = "ai_vision:stream:preview:"
CAMERA_PREVIEW_META_PREFIX = "ai_vision:camera_preview_meta:"
EVENT_CHANNEL = "ai_vision:events"


def camera_preview_stream_channel(session_id: str) -> str:
    return f"{PREVIEW_STREAM_PREFIX}{session_id}"


class RedisService:
    def __init__(self, client: aioredis.Redis):
        self._client = client

    # ── Task Queue (Worker jobs) ──

    async def enqueue_task(self, payload: str) -> None:
        await self._client.rpush(TASK_QUEUE_KEY, payload)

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
            await pubsub.aclose()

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
            await pubsub.aclose()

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
            await pubsub.aclose()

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
