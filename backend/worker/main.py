import asyncio
import contextlib
import json
import logging
import signal
import sys
import time
import uuid

import redis.asyncio as aioredis

from app.core.worker_redis_keys import WORKER_CONTROL_CHANNEL, worker_reload_result_key
from worker import metrics as worker_metrics
from worker.auto_label_runner import consume_auto_label
from worker.camera_preview_runner import run_camera_preview
from worker.config import WorkerSettings, get_worker_settings
from worker.evaluation_runner import consume_evaluations
from worker.face_enroll_consumer import process_face_enroll_tasks
from worker.model_cache import (
    hot_reload_models_if_idle,
    release_warmup_holds,
    warm_models_on_startup,
)
from worker.pipeline_runner import run_pipeline
from worker.playground_consumer import process_playground_queue
from worker.worker_activity import ml_background_jobs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("worker")

TASK_QUEUE_KEY = "ai_vision:task_queue"
WORKER_ID = uuid.uuid4().hex

active_pipelines: dict[str, asyncio.Task] = {}
stop_events: dict[str, asyncio.Event] = {}

active_previews: dict[str, asyncio.Task] = {}
preview_stop_events: dict[str, asyncio.Event] = {}


async def heartbeat_task(redis_client: aioredis.Redis) -> None:
    """Send heartbeat + resource snapshot to Redis every 10 seconds."""
    heartbeat_key = f"ai_vision:worker_heartbeat:{WORKER_ID}"
    logger.info("Starting heartbeat task for worker %s", WORKER_ID)
    while True:
        try:
            bg = ml_background_jobs()
            stats: dict = {
                "worker_id": WORKER_ID,
                "active_pipelines": len(active_pipelines),
                "active_previews": len(active_previews),
                "active_face_enroll_jobs": bg["face_enroll"],
                "active_playground_jobs": bg["playground"],
                "timestamp": time.time(),
            }
            worker_metrics.pipeline_active.set(len(active_pipelines))
            worker_metrics.update_gpu_memory()
            try:
                qlen = int(await redis_client.llen(TASK_QUEUE_KEY) or 0)
                worker_metrics.task_queue_length.set(qlen)
                stats["task_queue_length"] = qlen
            except Exception:
                logger.debug("task_queue_length gauge refresh failed", exc_info=True)
            try:
                import psutil

                proc = psutil.Process()
                stats["rss_mb"] = round(proc.memory_info().rss / (1024 * 1024), 2)
                stats["cpu_percent"] = round(proc.cpu_percent(interval=None), 2)
            except Exception:
                pass
            try:
                import torch

                if torch.cuda.is_available():
                    stats["cuda_allocated_mb"] = round(
                        float(torch.cuda.memory_allocated()) / (1024 * 1024), 2
                    )
                    stats["cuda_reserved_mb"] = round(
                        float(torch.cuda.memory_reserved()) / (1024 * 1024), 2
                    )
            except Exception:
                pass
            payload = json.dumps(stats, separators=(",", ":"))
            await redis_client.set(heartbeat_key, payload, ex=45)
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in heartbeat task")
            await asyncio.sleep(10)


async def control_listener(
    redis_client: aioredis.Redis, settings: WorkerSettings
) -> None:
    """รับคำสั่งจาก Redis pub/sub (เช่น reload โมเดล) โดยไม่แตะแคชขณะมี pipeline/preview รันอยู่."""
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(WORKER_CONTROL_CHANNEL)
    logger.info("Worker control listener subscribed to %s", WORKER_CONTROL_CHANNEL)
    try:
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            raw = message.get("data")
            if raw is None:
                continue
            s = raw.decode() if isinstance(raw, bytes) else raw
            try:
                data = json.loads(s)
                action = data.get("action")
            except json.JSONDecodeError:
                action = None
            if action != "reload_models":
                continue
            bg = ml_background_jobs()
            result = await asyncio.to_thread(
                hot_reload_models_if_idle,
                settings,
                active_pipelines=len(active_pipelines),
                active_previews=len(active_previews),
                active_face_enroll_jobs=bg["face_enroll"],
                active_playground_jobs=bg["playground"],
            )
            logger.info("worker_control reload_models result=%s", result)
            try:
                payload = json.dumps(
                    {
                        "worker_id": WORKER_ID,
                        "result": result,
                        "timestamp": time.time(),
                    },
                    separators=(",", ":"),
                )
                await redis_client.set(
                    worker_reload_result_key(WORKER_ID),
                    payload.encode("utf-8"),
                    ex=120,
                )
            except Exception:
                logger.exception("Failed to write worker_reload_result to Redis")
    except asyncio.CancelledError:
        raise
    finally:
        try:
            await pubsub.unsubscribe(WORKER_CONTROL_CHANNEL)
        except Exception:
            logger.exception("control_listener unsubscribe failed")
        try:
            await pubsub.close()
        except Exception:
            logger.exception("control_listener pubsub close failed")


async def handle_start(task: dict, redis_client: aioredis.Redis) -> None:
    pipeline_id = task["pipeline_id"]

    if pipeline_id in active_pipelines:
        logger.info(
            "Pipeline %s already running — stopping before restart", pipeline_id
        )
        old_evt = stop_events.get(pipeline_id)
        if old_evt:
            old_evt.set()
        old_task = active_pipelines.get(pipeline_id)
        if old_task:
            await asyncio.wait([old_task], timeout=15)
            if not old_task.done():
                old_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await old_task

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
    old_task = active_pipelines.get(pipeline_id)
    if stop_event:
        stop_event.set()
        logger.info("Stop signal sent to pipeline %s", pipeline_id)
        if old_task is not None:
            # Wait for the runner finally (persist stopped) before accepting a
            # new start for the same id — avoids stop/start races.
            await asyncio.wait([old_task], timeout=20)
            if not old_task.done():
                old_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await old_task
    else:
        logger.warning("Pipeline %s not found in active pipelines", pipeline_id)


async def handle_camera_preview_start(task: dict, redis_client: aioredis.Redis) -> None:
    preview_id = task["preview_session_id"]
    stream_url = task.get("stream_url") or ""

    if preview_id in active_previews:
        logger.warning("Preview %s already running, restarting", preview_id)
        old_evt = preview_stop_events.get(preview_id)
        if old_evt:
            old_evt.set()
        old_task = active_previews.get(preview_id)
        if old_task:
            await asyncio.wait([old_task], timeout=5)

    stop_event = asyncio.Event()
    preview_stop_events[preview_id] = stop_event

    async_task = asyncio.create_task(
        run_camera_preview(
            preview_id,
            stream_url,
            task.get("camera_protocol"),
            redis_client,
            stop_event,
        ),
        name=f"camera-preview-{preview_id}",
    )
    active_previews[preview_id] = async_task
    logger.info("Camera preview %s started", preview_id)

    async def _cleanup_preview(t: asyncio.Task) -> None:
        active_previews.pop(preview_id, None)
        preview_stop_events.pop(preview_id, None)
        logger.info("Camera preview %s task cleaned up", preview_id)

    async_task.add_done_callback(lambda t: asyncio.ensure_future(_cleanup_preview(t)))


async def handle_camera_preview_stop(task: dict) -> None:
    preview_id = task.get("preview_session_id")
    if not preview_id:
        return
    stop_event = preview_stop_events.get(preview_id)
    if stop_event:
        stop_event.set()
        logger.info("Stop signal sent to camera preview %s", preview_id)
    else:
        logger.warning("Camera preview %s not found in active previews", preview_id)


async def process_tasks(redis_client: aioredis.Redis) -> None:
    """Drain the shared task queue without serializing handlers.

    ``handle_start`` may wait up to 15s for a restart — awaiting it inline used
    to block every other start/stop/preview on this worker. Cap concurrency so
    a stampede of starts cannot exhaust the event loop / GPU load path.
    """
    logger.info("Worker listening for tasks on queue: %s", TASK_QUEUE_KEY)
    max_inflight = 8
    inflight: set[asyncio.Task[None]] = set()

    async def _run_handler(coro) -> None:
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Task handler failed")

    while True:
        try:
            # Prune finished handlers.
            done = {t for t in inflight if t.done()}
            for t in done:
                with contextlib.suppress(Exception):
                    t.result()
            inflight -= done

            if len(inflight) >= max_inflight:
                await asyncio.wait(inflight, return_when=asyncio.FIRST_COMPLETED)
                continue

            result = await redis_client.blpop(TASK_QUEUE_KEY, timeout=1)
            if result is None:
                continue

            _, raw_payload = result
            payload = (
                raw_payload.decode() if isinstance(raw_payload, bytes) else raw_payload
            )

            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON payload: %s", payload[:200])
                continue

            from ivap_vision.jobs import job_version_supported

            if not job_version_supported(task):
                logger.error(
                    "Unsupported task version=%s payload=%s",
                    task.get("version"),
                    payload[:200],
                )
                continue

            action = task.get("action")

            if not action:
                logger.error("Missing action in task: %s", payload[:200])
                continue

            if action in ("camera_preview_start", "camera_preview_stop"):
                logger.info(
                    "Received task: action=%s, preview=%s",
                    action,
                    task.get("preview_session_id"),
                )
                if action == "camera_preview_start":
                    preview_id = task.get("preview_session_id")
                    stream_url = task.get("stream_url", "")
                    if not preview_id or not stream_url:
                        logger.error("Invalid camera_preview_start payload")
                        continue
                    inflight.add(
                        asyncio.create_task(
                            _run_handler(
                                handle_camera_preview_start(task, redis_client)
                            )
                        )
                    )
                else:
                    inflight.add(
                        asyncio.create_task(
                            _run_handler(handle_camera_preview_stop(task))
                        )
                    )
                continue

            pipeline_id = task.get("pipeline_id")
            if not pipeline_id:
                logger.error("Missing pipeline_id in task: %s", payload[:200])
                continue

            logger.info("Received task: action=%s, pipeline=%s", action, pipeline_id)

            if action == "start":
                inflight.add(
                    asyncio.create_task(_run_handler(handle_start(task, redis_client)))
                )
            elif action == "stop":
                inflight.add(asyncio.create_task(_run_handler(handle_stop(task))))
            else:
                logger.warning("Unknown action: %s", action)

        except asyncio.CancelledError:
            for t in inflight:
                t.cancel()
            if inflight:
                await asyncio.gather(*inflight, return_exceptions=True)
            break
        except Exception:
            logger.exception("Error processing task")
            await asyncio.sleep(1)


async def shutdown(redis_client: aioredis.Redis) -> None:
    logger.info(
        "Shutting down worker, stopping %d active pipelines...", len(active_pipelines)
    )

    for stop_event in stop_events.values():
        stop_event.set()

    for stop_event in preview_stop_events.values():
        stop_event.set()

    tasks = list(active_pipelines.values()) + list(active_previews.values())
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    release_warmup_holds()

    try:
        from worker import kafka_publisher

        await kafka_publisher.stop()
    except Exception:
        logger.exception("kafka_publisher.stop() failed")

    await redis_client.aclose()
    logger.info("Worker shutdown complete")


async def main() -> None:
    settings = get_worker_settings()

    # Enlarge the asyncio default thread pool when configured — frame capture,
    # JPEG encode and blocking inference all run via asyncio.to_thread, so the
    # default min(32, cpu+4) can throttle high camera counts.
    if settings.WORKER_THREAD_POOL_SIZE > 0:
        from concurrent.futures import ThreadPoolExecutor

        asyncio.get_running_loop().set_default_executor(
            ThreadPoolExecutor(
                max_workers=settings.WORKER_THREAD_POOL_SIZE,
                thread_name_prefix="ivap-worker",
            )
        )
        logger.info(
            "Default thread pool sized to %d workers", settings.WORKER_THREAD_POOL_SIZE
        )

    if settings.ENABLE_METRICS_EXPORTER:
        worker_metrics.start_metrics_server(settings.METRICS_PORT)

    redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=False)

    try:
        await redis_client.ping()
        logger.info("Connected to Redis at %s", settings.REDIS_URL)
    except Exception:
        logger.exception("Failed to connect to Redis")
        sys.exit(1)

    if settings.WORKER_MODEL_WARMUP.strip():
        try:
            await asyncio.to_thread(warm_models_on_startup, settings)
        except Exception:
            logger.exception("WORKER_MODEL_WARMUP failed — continuing without warmup")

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
    heartbeat = asyncio.create_task(heartbeat_task(redis_client))
    face_enroll = asyncio.create_task(process_face_enroll_tasks(redis_client))
    playground_q = asyncio.create_task(process_playground_queue(redis_client))
    control = asyncio.create_task(control_listener(redis_client, settings))
    # Data retention is now owned by the API's leader-gated maintenance
    # supervisor (exactly-once across replicas) — see app/main.py and
    # worker/retention_policy.start_data_retention. Not run per-worker anymore.
    evaluation = asyncio.create_task(consume_evaluations(redis_client))
    auto_label = asyncio.create_task(consume_auto_label(redis_client))

    await shutdown_event.wait()

    task.cancel()
    heartbeat.cancel()
    face_enroll.cancel()
    playground_q.cancel()
    control.cancel()
    evaluation.cancel()
    auto_label.cancel()
    try:
        await asyncio.gather(
            task,
            heartbeat,
            face_enroll,
            playground_q,
            control,
            evaluation,
            auto_label,
            return_exceptions=True,
        )
    except asyncio.CancelledError:
        pass

    await shutdown(redis_client)


if __name__ == "__main__":
    asyncio.run(main())
