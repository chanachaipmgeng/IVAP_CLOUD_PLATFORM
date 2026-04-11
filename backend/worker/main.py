import asyncio
import json
import logging
import signal
import sys

import redis.asyncio as aioredis

from worker.config import get_worker_settings
from worker.pipeline_runner import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("worker")

TASK_QUEUE_KEY = "ai_vision:task_queue"

active_pipelines: dict[str, asyncio.Task] = {}
stop_events: dict[str, asyncio.Event] = {}


async def handle_start(task: dict, redis_client: aioredis.Redis) -> None:
    pipeline_id = task["pipeline_id"]

    if pipeline_id in active_pipelines:
        logger.warning("Pipeline %s is already running, ignoring start", pipeline_id)
        return

    stop_event = asyncio.Event()
    stop_events[pipeline_id] = stop_event

    async_task = asyncio.create_task(
        run_pipeline(task, redis_client, stop_event),
        name=f"pipeline-{pipeline_id}",
    )
    active_pipelines[pipeline_id] = async_task
    logger.info("Pipeline %s started", pipeline_id)

    async def _cleanup(t: asyncio.Task) -> None:
        active_pipelines.pop(pipeline_id, None)
        stop_events.pop(pipeline_id, None)
        logger.info("Pipeline %s task cleaned up", pipeline_id)

    async_task.add_done_callback(lambda t: asyncio.ensure_future(_cleanup(t)))


async def handle_stop(task: dict) -> None:
    pipeline_id = task["pipeline_id"]

    stop_event = stop_events.get(pipeline_id)
    if stop_event:
        stop_event.set()
        logger.info("Stop signal sent to pipeline %s", pipeline_id)
    else:
        logger.warning("Pipeline %s not found in active pipelines", pipeline_id)


async def process_tasks(redis_client: aioredis.Redis) -> None:
    logger.info("Worker listening for tasks on queue: %s", TASK_QUEUE_KEY)

    while True:
        try:
            result = await redis_client.blpop(TASK_QUEUE_KEY, timeout=1)
            if result is None:
                continue

            _, raw_payload = result
            payload = raw_payload.decode() if isinstance(raw_payload, bytes) else raw_payload

            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON payload: %s", payload[:200])
                continue

            action = task.get("action")
            pipeline_id = task.get("pipeline_id")

            if not action or not pipeline_id:
                logger.error("Missing action or pipeline_id in task: %s", payload[:200])
                continue

            logger.info("Received task: action=%s, pipeline=%s", action, pipeline_id)

            if action == "start":
                await handle_start(task, redis_client)
            elif action == "stop":
                await handle_stop(task)
            else:
                logger.warning("Unknown action: %s", action)

        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error processing task")
            await asyncio.sleep(1)


async def shutdown(redis_client: aioredis.Redis) -> None:
    logger.info("Shutting down worker, stopping %d active pipelines...", len(active_pipelines))

    for pipeline_id, stop_event in stop_events.items():
        stop_event.set()

    tasks = list(active_pipelines.values())
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    await redis_client.aclose()
    logger.info("Worker shutdown complete")


async def main() -> None:
    settings = get_worker_settings()

    redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=False)

    try:
        await redis_client.ping()
        logger.info("Connected to Redis at %s", settings.REDIS_URL)
    except Exception:
        logger.exception("Failed to connect to Redis")
        sys.exit(1)

    loop = asyncio.get_event_loop()
    shutdown_event = asyncio.Event()

    def _signal_handler():
        shutdown_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass

    task = asyncio.create_task(process_tasks(redis_client))

    await shutdown_event.wait()

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    await shutdown(redis_client)


if __name__ == "__main__":
    asyncio.run(main())
